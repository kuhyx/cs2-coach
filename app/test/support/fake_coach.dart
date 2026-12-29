import 'dart:convert';
import 'dart:io';

import 'package:cs2_coach/data/coach_api.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'fixtures.dart';
import 'phone_fixtures.dart';

/// A 1x1 transparent PNG.
final png = base64Decode(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA'
  '60e6kgAAAABJRU5ErkJggg==',
);

/// A coach on a MockClient: serves [state] and records every POST.
class FakeCoach {
  FakeCoach({Map<String, dynamic>? state}) : state = state ?? stateJson();

  Map<String, dynamic> state;
  final posts = <(String, Map<String, dynamic>)>[];
  final gets = <String>[];

  /// Answers POST action -> (status, body); default 200 {"ok": true}.
  final postReplies = <String, (int, Object?)>{};

  /// Whether the phone cannot reach the coach at all (airplane mode).
  bool down = false;

  /// The phone-sized copies the coach serves (path -> bytes); a path in
  /// [preparing] answers 409 instead.
  final phone = <String, List<int>>{};
  final preparing = <String>{};

  /// Paths that fail with 500.
  final failing = <String>{};

  Map<String, dynamic> radar = {
    'de_mirage': {'pos_x': -3230, 'pos_y': 1713, 'scale': 5},
    'de_nuke': {'pos_x': -3453, 'pos_y': 2887, 'scale': 7, 'lower_below': -495},
  };

  Map<String, dynamic> replay = replayJson();

  /// /api/callouts and /api/callouts/de_mirage.
  Map<String, dynamic> callouts = {
    'maps': [
      {
        'map': 'de_mirage',
        'total': 4,
        'known': 1,
        'due': 1,
        'played': 4,
        'rev': '4-0',
      },
      {'map': 'de_nuke', 'total': 29, 'known': 0, 'due': 0, 'played': 0},
    ],
  };
  Map<String, dynamic> calloutQuiz = calloutQuizJson();

  /// /api/gamefacts and /api/lineups, the phone drills' data.
  Map<String, dynamic> gameFacts = gameFactsJson();
  Map<String, dynamic> lineups = lineupsJson();

  /// /api/change/<sha>'s whole messages.
  Map<String, String> bodies = {};

  /// /api/health's Steam part: the token and the login's step.
  String steamToken = 'ok';
  Map<String, dynamic> login = {'state': 'idle'};

  /// The rest of /api/health: CS2, services, demos, lock releases.
  Map<String, dynamic> health = {
    'cs2': {'present': true, 'ready': true, 'pct': 100},
    'units': {
      'cs2-coach-inputrec.service': true,
      'cs2-coach-ingest.path': true,
      'cs2-coach-report.timer': true,
    },
    'demos': 3,
    'releases': {'active': false, 'recent': <Object>[]},
  };

  late final client = MockClient(_handle);
  late final api = CoachApi(
    const CoachConfig(baseUrl: 'http://pc:8765', token: 't'),
    client: client,
  );

  /// The same coach, whose restarts (502/503) are not waited out.
  CoachApi get impatient => CoachApi(
    api.config,
    client: client,
    restartWait: Duration.zero,
    retryEvery: Duration.zero,
  );

  /// The token the coach wants; null takes any.
  String? token;

  Future<http.Response> _handle(http.Request r) async {
    final path = r.url.path;
    if (down) throw const SocketException('Network is unreachable');
    if (token != null && r.headers['X-CS2C-App'] != token) {
      return http.Response('{"error":"token"}', 403);
    }
    if (failing.contains(path)) return http.Response('{"error":"down"}', 500);
    if (r.method == 'GET' && path.startsWith('/api/phone')) {
      return _phone(r, path);
    }
    if (r.method == 'POST') {
      final action = path.split('/').last;
      posts.add((action, jsonDecode(r.body) as Map<String, dynamic>));
      final (status, body) = postReplies[action] ?? (200, {'ok': true});
      return http.Response(jsonEncode(body), status);
    }
    if (path == '/api/health') {
      return _json({
        ...health,
        'steam': {'token': steamToken, 'login': login},
      });
    }
    gets.add(path);
    if (path == '/api/app/state') return _json(state);
    if (path == '/api/radar') return _json(radar);
    if (path == '/api/gamefacts') return _json(gameFacts);
    if (path == '/api/lineups') return _json(lineups);
    if (path == '/api/callouts') return _json(callouts);
    if (path == '/api/callouts/de_mirage') return _json(calloutQuiz);
    if (path == '/api/callouts/de_nuke') {
      return _json({'map': 'de_nuke', 'places': <Object>[]});
    }
    if (path.startsWith('/api/radar/')) return http.Response.bytes(png, 200);
    if (path.startsWith('/api/replay/')) return _json(replay);
    if (path.startsWith('/api/change/')) {
      return _json({'body': bodies[path.split('/').last]});
    }
    return http.Response('{"error":"not found"}', 404);
  }

  http.Response _phone(http.Request r, String path) {
    if (preparing.contains(path)) {
      return http.Response('{"error":"preparing"}', 409);
    }
    final bytes = phone[path];
    if (bytes == null) return http.Response('{"error":"video"}', 404);
    final from = RegExp(r'bytes=(\d+)-').firstMatch(r.headers['Range'] ?? '');
    if (from == null) return http.Response.bytes(bytes, 200);
    final at = int.parse(from.group(1)!);
    if (at >= bytes.length) return http.Response('', 416);
    return http.Response.bytes(bytes.sublist(at), 206);
  }

  static http.Response _json(Object body) => http.Response(
    jsonEncode(body),
    200,
    headers: {'content-type': 'application/json'},
  );
}

/// Mirage's names in quiz order; the first in box [box].
Map<String, dynamic> calloutQuizJson({int box = 0}) => {
  'map': 'de_mirage',
  'known_at': 2,
  'intervals': [600, 86400],
  'miss_s': 300,
  'rev': '4-0',
  'places': [
    {
      'place': 'BombsiteA',
      'name': 'A Site',
      'box': box,
      'polys': [
        {
          'lower': false,
          'pts': [
            [100, 100],
            [300, 100],
            [300, 300],
            [100, 300],
          ],
        },
      ],
    },
    {
      'place': 'Palace',
      'name': 'Palace',
      'box': 2,
      'polys': [
        {
          'lower': false,
          'pts': [
            [600, 600],
            [800, 600],
            [800, 800],
          ],
        },
      ],
    },
    {
      'place': 'Underpass',
      'name': 'Underpass',
      'box': 1,
      'polys': [
        {
          'lower': true,
          'pts': [
            [400, 400],
            [500, 400],
            [500, 500],
          ],
        },
      ],
    },
    {'place': 'Nowhere', 'name': 'Nowhere', 'polys': <Object>[]},
  ],
};

/// A 2-round replay on mirage: kuhy (me) and one enemy (x).
Map<String, dynamic> replayJson({String map = 'de_mirage'}) => {
  'v': 1,
  'map': map,
  'player': 'me',
  'step_s': 0.5,
  'players': {
    'me': {'name': 'kuhy'},
    'x': {'name': 'enemy'},
    'y': {'name': 'mate'},
  },
  'rounds': [
    {
      'round': 1,
      'side': 'T',
      'winner': 'CT',
      'len_s': 3,
      'teams': {'me': 'T', 'x': 'CT', 'y': 'T'},
      'pos': {
        'me': [
          [-1000, 0, 0, 0, 100],
          [-990, 10, 0, 90, 100],
          [-980, 20, -600, 180, 50],
          null,
        ],
        'x': [
          [-500, -500, 0, 270, 100],
          [-500, -500, 0, 270, 100],
          [-500, -500, 0, 270, 100],
          [-500, -500, 0, 270, 100],
        ],
        'y': [null, null],
      },
      'kills': [
        {
          't': 1.5,
          'killer': 'x',
          'victim': 'me',
          'weapon': 'ak47',
          'hs': true,
          'k': [-500, -500],
          'v': [-980, 20],
        },
        {
          't': 1.6,
          'killer': '',
          'victim': 'y',
          'weapon': 'world',
          'hs': false,
          'k': null,
          'v': null,
        },
      ],
      'nades': [
        {
          't': 0.5,
          'kind': 'smoke',
          'by': 'me',
          'at': [-800, -100, 0],
        },
        {
          't': 0.5,
          'kind': 'fire',
          'by': 'x',
          'at': [-700, -100, 0],
        },
        {
          't': 0.5,
          'kind': 'flash',
          'by': 'x',
          'at': [-600, -100, 0],
        },
        {
          't': 0.5,
          'kind': 'he',
          'by': 'x',
          'at': [-650, -100, 0],
        },
        {
          't': 0.5,
          'kind': 'decoy',
          'by': 'x',
          'at': [-650, -150, -900],
        },
      ],
      'bomb': [
        {
          't': 1,
          'what': 'planted',
          'at': [-900, -200],
        },
        {'t': 2, 'what': 'exploded', 'at': null},
      ],
    },
    {
      'round': 2,
      'side': 'T',
      'winner': 'T',
      'len_s': 1,
      'teams': {'me': 'T', 'x': 'CT'},
      'pos': {
        'me': [
          [-1000, 0, 0, 0, 100],
        ],
      },
      'kills': <dynamic>[],
      'nades': <dynamic>[],
      'bomb': <dynamic>[],
    },
  ],
};
