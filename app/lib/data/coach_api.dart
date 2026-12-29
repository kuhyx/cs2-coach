/// The coach's HTTP API on the PC (coach.gui and coach.gui_app).
///
/// On the phone it is reached over WireGuard or the LAN, on the desktop over
/// 127.0.0.1; every request carries the app token in `X-CS2C-App`.
library;

import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:cs2_coach/site_app.dart';
import 'package:http/http.dart' as http;
import 'package:http/io_client.dart';

/// Where the coach runs and the token it wants.
class CoachConfig {
  /// A config for [baseUrl] (no trailing slash) with [token].
  const new({required this.baseUrl, required this.token});

  /// The phone build's defaults: `--dart-define CS2C_HOST=...` and
  /// `CS2C_TOKEN=...`, set by the deploy.
  factory fromEnvironment({
    String Function(String path)? readFile,
    String? home,
    bool? desktop,
  }) {
    const host = String.fromEnvironment(
      'CS2C_HOST',
      // the public browser version names no host
      defaultValue: siteApp ? '' : 'https://cs2.kuhy.duckdns.org',
    );
    const token = String.fromEnvironment('CS2C_TOKEN');
    final onDesktop = desktop ?? Platform.isLinux;
    if (!onDesktop) return const CoachConfig(baseUrl: host, token: token);
    return CoachConfig(
      baseUrl: 'http://127.0.0.1:8765',
      token: _desktopToken(
        readFile ?? (path) => File(path).readAsStringSync(),
        home ?? Platform.environment['HOME'] ?? '',
      ),
    );
  }

  /// The coach's base URL, such as `http://10.8.0.1:8765`.
  final String baseUrl;

  /// The app token (data/app_token on the PC).
  final String token;

  static String _desktopToken(String Function(String) read, String home) {
    try {
      return read('$home/src/cs2-coach/data/app_token').trim();
    } on FileSystemException {
      return '';
    }
  }

  /// The request headers every call sends.
  Map<String, String> get headers => {'X-CS2C-App': token};

  /// The absolute URL of [path] (which starts with a slash).
  Uri url(String path) => Uri.parse('$baseUrl$path');
}

/// A failed call: the HTTP status (0 when the coach was not reachable).
class CoachApiException implements Exception {
  /// A failure with [status], the server's [message] (its error code, such
  /// as `busy` or `score`) and its [detail].
  const new(this.status, this.message, [this.detail]);

  /// The HTTP status, or 0 for a network error.
  final int status;

  /// What went wrong: the coach's error code or the response text.
  final String message;

  /// The coach's `detail` (finish's evidence when it wants a typed score).
  final Object? detail;

  @override
  String toString() => status == 0 ? message : 'HTTP $status: $message';
}

/// A request that certainly never reached the coach, so asking someone else
/// cannot make it answered twice (offline/phone_read.dart).
class CoachUnreached extends CoachApiException {
  /// See [CoachApiException].
  const new(super.status, super.message, [super.detail]);
}

/// The network errors of a connection that was never made.
const _neverConnected = [
  'Connection refused',
  'HTTP connection timed out',
  'Connection failed',
  'No route to host',
  'Network is unreachable',
  'Failed host lookup',
];

/// Typed access to the coach's endpoints.
class CoachApi {
  /// An API over [client] (injected so tests can fake the server).
  new(
    this.config, {
    http.Client? client,
    this.restartWait = const Duration(seconds: 10),
    this.retryEvery = const Duration(milliseconds: 500),
  }) : _client =
           client ?? IOClient(HttpClient()..connectionTimeout = connectWait);

  /// How long a connect waits: the phone in airplane mode or off the network
  /// must find out it is offline in seconds, not minutes.
  static const connectWait = Duration(seconds: 8);

  /// How long a call waits out a coach restart (run.sh restarts it for new
  /// code, mid-drill too): it resends while the coach refuses the connection
  /// (or the phone's proxy answers 502/503), so the request never arrived.
  final Duration restartWait;

  /// The pause between those tries.
  final Duration retryEvery;

  /// Where the coach is (changed when kuhy connects the app elsewhere).
  CoachConfig config;
  final http.Client _client;

  /// GETs [path] and decodes its JSON object.
  Future<Map<String, dynamic>> getJson(String path) async =>
      decodeObject(await getText(path));

  /// GETs [path] as text (what the app keeps on the phone as it came).
  Future<String> getText(String path) async {
    final response = await _send(
      () => _client.get(config.url(path), headers: config.headers),
      again: true,
    );
    return utf8.decode(response.bodyBytes);
  }

  /// Downloads [path] into [part], continuing what it already holds (HTTP
  /// Range), so a video that was cut off by the network is not fetched again
  /// from the start. Throws the coach's answer when it is not the file: 409
  /// `preparing` while the coach still makes the phone-sized copy.
  Future<void> download(String path, File part) async {
    final have = part.existsSync() ? part.lengthSync() : 0;
    final request = http.Request('GET', config.url(path))
      ..headers.addAll({
        ...config.headers,
        if (have > 0) 'Range': 'bytes=$have-',
      });
    final http.StreamedResponse response;
    try {
      response = await _client.send(request);
    } on Exception catch (error) {
      throw CoachApiException(0, 'The coach is not reachable: $error');
    }
    final code = response.statusCode;
    if (code == 416) return; // the part is already the whole file
    if (code != 200 && code != 206) {
      final (message, detail) = _error(
        await http.Response.fromStream(response),
      );
      throw CoachApiException(code, message, detail);
    }
    final out = part.openSync(
      mode: code == 206 ? FileMode.append : FileMode.write,
    );
    try {
      await response.stream.forEach(out.writeFromSync);
    } on Exception catch (error) {
      throw CoachApiException(0, 'The download broke off: $error');
    } finally {
      out.closeSync();
    }
  }

  /// GETs [path] as raw bytes (the radar images).
  Future<Uint8List> getBytes(String path) async {
    final response = await _send(
      () => _client.get(config.url(path), headers: config.headers),
      again: true,
    );
    return response.bodyBytes;
  }

  /// POSTs [body] to `/api/<action>` (start, finish, suggestion, ...).
  Future<void> post(String action, Map<String, Object?> body) async {
    await _send(
      () => _client.post(
        config.url('/api/$action'),
        headers: {...config.headers, 'Content-Type': 'application/json'},
        body: jsonEncode(body),
      ),
    );
  }

  /// The radar image URL of [map] (`de_nuke_lower` for a lower floor).
  Uri radarImage(String map) => config.url('/api/radar/$map.png');

  /// The phone-sized copy of review [reviewId]'s video (coach.phonevideo).
  String phoneVideo(String reviewId) => '/api/phonevideo/$reviewId';

  /// The session video URL of review [reviewId] (HTTP Range for seeking).
  Uri video(String reviewId) => config.url('/api/video/$reviewId');

  Future<http.Response> _send(
    Future<http.Response> Function() call, {
    bool again = false,
  }) async {
    final response = await _reach(call, again: again);
    if (response.statusCode != 200) {
      final (message, detail) = _error(response);
      final code = response.statusCode;
      // a gateway's 502/503: the coach behind it never got the request
      throw code == 502 || code == 503
          ? CoachUnreached(code, message, detail)
          : CoachApiException(code, message, detail);
    }
    return response;
  }

  /// [again]: a read, so one that broke off is asked once more. Android closes
  /// an app's connections once it leaves the screen, and the first call after
  /// it is back can get a dead one.
  Future<http.Response> _reach(
    Future<http.Response> Function() call, {
    required bool again,
  }) async {
    final end = DateTime.now().add(restartWait);
    var retry = again;
    while (true) {
      try {
        final response = await call();
        final restarting = const {502, 503}.contains(response.statusCode);
        if (!restarting || !DateTime.now().isBefore(end)) return response;
      } on Exception catch (error) {
        if (retry && !_neverConnected.any('$error'.contains)) {
          retry = false;
          continue;
        }
        if (!'$error'.contains('Connection refused') ||
            !DateTime.now().isBefore(end)) {
          final message = 'The coach is not reachable: $error';
          throw _neverConnected.any('$error'.contains)
              ? CoachUnreached(0, message)
              : CoachApiException(0, message);
        }
      }
      await Future<void>.delayed(retryEvery);
    }
  }

  static (String, Object?) _error(http.Response response) {
    try {
      final body = jsonDecode(response.body);
      if (body is Map && body['error'] != null) {
        return ('${body['error']}', body['detail']);
      }
    } on FormatException {
      return (response.body, null);
    }
    return (response.body, null);
  }

  /// [text] as a JSON object.
  static Map<String, dynamic> decodeObject(String text) {
    final body = jsonDecode(text);
    if (body is Map<String, dynamic>) return body;
    throw const CoachApiException(200, 'not a JSON object');
  }
}
