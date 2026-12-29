import 'dart:convert';
import 'dart:io';

import 'package:cs2_coach/data/coach_api.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  const config = CoachConfig(baseUrl: 'http://pc:8765', token: 'tok');

  group('CoachConfig', () {
    test('the phone takes the build defines', () {
      final c = CoachConfig.fromEnvironment(desktop: false);
      expect(c.baseUrl, 'https://cs2.kuhy.duckdns.org');
      expect(c.token, '');
    });

    test('the desktop reads the token file on loopback', () {
      final c = CoachConfig.fromEnvironment(
        desktop: true,
        home: '/h',
        readFile: (path) => path == '/h/src/cs2-coach/data/app_token'
            ? 'secret\n'
            : throw const FileSystemException('none'),
      );
      expect(c.baseUrl, 'http://127.0.0.1:8765');
      expect(c.token, 'secret');
      expect(c.headers, {'X-CS2C-App': 'secret'});
    });

    test('a missing token file is an empty token', () {
      final c = CoachConfig.fromEnvironment(
        desktop: true,
        readFile: (_) => throw const FileSystemException('none'),
      );
      expect(c.token, '');
      expect(CoachConfig.fromEnvironment().baseUrl, isNotEmpty);
    });
  });

  group('CoachApi', () {
    test('GET sends the token and decodes the object', () async {
      late http.Request seen;
      final api = CoachApi(
        config,
        client: MockClient((request) async {
          seen = request;
          return http.Response.bytes(utf8.encode('{"a": "é"}'), 200);
        }),
      );
      expect(await api.getJson('/api/app/state'), {'a': 'é'});
      expect(seen.url.toString(), 'http://pc:8765/api/app/state');
      expect(seen.headers['X-CS2C-App'], 'tok');
    });

    test('POST sends JSON to the action', () async {
      late http.Request seen;
      final api = CoachApi(
        config,
        client: MockClient((request) async {
          seen = request;
          return http.Response('{"ok": true}', 200);
        }),
      );
      await api.post('suggestion', {'id': '1-0', 'choice': 'skip'});
      expect(seen.method, 'POST');
      expect(seen.url.path, '/api/suggestion');
      expect(jsonDecode(seen.body), {'id': '1-0', 'choice': 'skip'});
      expect(seen.headers['Content-Type'], startsWith('application/json'));
    });

    test('errors carry the status and the server message', () async {
      Future<Object?> fails(http.Response response) async {
        final api = CoachApi(config, client: MockClient((_) async => response));
        try {
          await api.getJson('/x');
        } on CoachApiException catch (error) {
          return error.toString();
        }
        return null;
      }

      expect(
        await fails(http.Response('{"error": "app token"}', 403)),
        'HTTP 403: app token',
      );
      expect(await fails(http.Response('{"x": 1}', 500)), 'HTTP 500: {"x": 1}');
      expect(await fails(http.Response('oops', 502)), 'HTTP 502: oops');
      expect(
        await fails(http.Response('[1]', 200)),
        'HTTP 200: not a '
        'JSON object',
      );
    });

    test('errors carry the coach detail', () async {
      final api = CoachApi(
        config,
        client: MockClient(
          (_) async => http.Response('{"error": "score", "detail": 1}', 409),
        ),
      );
      await expectLater(
        api.post('finish', {}),
        throwsA(
          isA<CoachApiException>()
              .having((e) => e.message, 'message', 'score')
              .having((e) => e.detail, 'detail', 1),
        ),
      );
    });

    test('a network error is status 0', () async {
      final api = CoachApi(
        config,
        client: MockClient((_) async => throw const SocketException('down')),
      );
      await expectLater(
        api.getJson('/x'),
        throwsA(
          isA<CoachApiException>()
              .having((e) => e.status, 'status', 0)
              .having((e) => '$e', 'text', contains('not reachable')),
        ),
      );
    });

    test('a read that broke off is asked once more, a POST is not', () async {
      var calls = 0;
      final api = CoachApi(
        config,
        client: MockClient((_) async {
          if (calls++ == 0) throw const SocketException('Connection reset');
          return http.Response('{"ok":true}', 200);
        }),
      );
      expect(await api.getJson('/api/app/state'), {'ok': true});
      expect(calls, 2);
      calls = 0;
      await expectLater(
        api.post('start', const {}),
        throwsA(isA<CoachApiException>().having((e) => e.status, 's', 0)),
      );
      expect(calls, 1);
    });

    test('a coach restart is waited out, POSTs too', () async {
      var calls = 0;
      final api = CoachApi(
        config,
        retryEvery: Duration.zero,
        client: MockClient((r) async {
          calls++;
          if (calls == 1) {
            throw const SocketException('Connection refused');
          }
          if (calls == 2) return http.Response('bad gateway', 502);
          return http.Response('{"ok": true}', 200);
        }),
      );
      await api.post('finish', {});
      expect(calls, 3);
      expect(await api.getJson('/x'), {'ok': true});
    });

    test('a restart longer than restartWait is an error', () async {
      final refused = CoachApi(
        config,
        restartWait: Duration.zero,
        client: MockClient(
          (_) async => throw const SocketException('Connection refused'),
        ),
      );
      await expectLater(
        refused.getJson('/x'),
        throwsA(isA<CoachApiException>().having((e) => e.status, 's', 0)),
      );
      final proxy = CoachApi(
        config,
        restartWait: Duration.zero,
        client: MockClient((_) async => http.Response('down', 503)),
      );
      await expectLater(
        proxy.getJson('/x'),
        throwsA(isA<CoachApiException>().having((e) => e.status, 's', 503)),
      );
    });

    test('raw bytes', () async {
      final api = CoachApi(
        config,
        client: MockClient((r) async => http.Response.bytes([1, 2], 200)),
      );
      expect(await api.getBytes('/api/radar/de_x.png'), [1, 2]);
    });

    test('media URLs', () {
      final api = CoachApi(config);
      expect(
        '${api.radarImage('de_nuke_lower')}',
        'http://pc:8765/api/radar/de_nuke_lower.png',
      );
      expect('${api.video('17')}', 'http://pc:8765/api/video/17');
    });
  });

  group('download and text', () {
    Directory tmp() {
      final d = Directory.systemTemp.createTempSync('cs2c-dl');
      addTearDown(() => d.deleteSync(recursive: true));
      return d;
    }

    test('the default client and the text of a path', () async {
      expect(CoachApi(config), isNotNull);
      final api = CoachApi(
        config,
        client: MockClient((_) async => http.Response('{"a": 1}', 200)),
      );
      expect(await api.getText('/x'), '{"a": 1}');
      expect(api.phoneVideo('17'), '/api/phonevideo/17');
    });

    test('a whole file, then the rest of a cut-off one', () async {
      final seen = <String?>[];
      final api = CoachApi(
        config,
        client: MockClient((r) async {
          seen.add(r.headers['Range']);
          return r.headers['Range'] == null
              ? http.Response.bytes([1, 2, 3, 4], 200)
              : http.Response.bytes([3, 4], 206);
        }),
      );
      final part = File('${tmp().path}/v.part');
      await api.download('/v', part);
      expect(part.readAsBytesSync(), [1, 2, 3, 4]);
      part.writeAsBytesSync([1, 2]);
      await api.download('/v', part);
      expect(part.readAsBytesSync(), [1, 2, 3, 4]);
      expect(seen, [null, 'bytes=2-']);
    });

    test('a refusal, a finished part and a lost connection', () async {
      var answer = http.Response('{"error":"preparing"}', 409);
      final api = CoachApi(config, client: MockClient((_) async => answer));
      final part = File('${tmp().path}/v.part');
      await expectLater(
        api.download('/v', part),
        throwsA(
          isA<CoachApiException>()
              .having((e) => e.status, 'status', 409)
              .having((e) => e.message, 'message', 'preparing'),
        ),
      );
      part.writeAsBytesSync([1]);
      answer = http.Response('', 416);
      await api.download('/v', part);
      expect(part.readAsBytesSync(), [1]);
      final down = CoachApi(
        config,
        client: MockClient((_) async => throw const SocketException('gone')),
      );
      await expectLater(
        down.download('/v', part),
        throwsA(isA<CoachApiException>().having((e) => e.status, 's', 0)),
      );
    });

    test('a stream that breaks off keeps what came', () async {
      final api = CoachApi(
        config,
        client: MockClient.streaming((r, _) async {
          Stream<List<int>> body() async* {
            yield [1, 2];
            throw const SocketException('cut');
          }

          return http.StreamedResponse(body(), 200);
        }),
      );
      final part = File('${tmp().path}/v.part');
      await expectLater(
        api.download('/v', part),
        throwsA(isA<CoachApiException>().having((e) => e.status, 's', 0)),
      );
      expect(part.readAsBytesSync(), [1, 2]);
    });
  });
}
