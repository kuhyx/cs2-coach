import 'dart:convert';

import 'package:cs2_coach/data/coach_api.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'fixtures.dart';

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

  /// Paths that fail with 500.
  final failing = <String>{};

  Map<String, dynamic> radar = {
    'de_mirage': {'pos_x': -3230, 'pos_y': 1713, 'scale': 5},
    'de_nuke': {'pos_x': -3453, 'pos_y': 2887, 'scale': 7, 'lower_below': -495},
  };

  Map<String, dynamic> replay = replayJson();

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

  late final api = CoachApi(
    const CoachConfig(baseUrl: 'http://pc:8765', token: 't'),
    client: MockClient(_handle),
  );

  /// The token the coach wants; null takes any.
  String? token;

  Future<http.Response> _handle(http.Request r) async {
    final path = r.url.path;
    if (token != null && r.headers['X-CS2C-App'] != token) {
      return http.Response('{"error":"token"}', 403);
    }
    if (failing.contains(path)) return http.Response('{"error":"down"}', 500);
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
    if (path.startsWith('/api/radar/')) return http.Response.bytes(png, 200);
    if (path.startsWith('/api/replay/')) return _json(replay);
    if (path.startsWith('/api/change/')) {
      return _json({'body': bodies[path.split('/').last]});
    }
    return http.Response('{"error":"not found"}', 404);
  }

  static http.Response _json(Object body) => http.Response(
    jsonEncode(body),
    200,
    headers: {'content-type': 'application/json'},
  );
}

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
