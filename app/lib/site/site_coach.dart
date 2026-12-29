/// The coach of the public browser version: it answers the app's `/api` calls
/// from the visitor's own browser storage, so the app runs unchanged and
/// nothing leaves the page.
library;

import 'dart:convert';
import 'dart:math';

import 'package:cs2_coach/data/callouts.dart';
import 'package:cs2_coach/data/json.dart';
import 'package:cs2_coach/data/rating_target.dart';
import 'package:cs2_coach/site/plan_data.dart';
import 'package:cs2_coach/site/samples.dart';
import 'package:cs2_coach/site/sandbox_map.dart';
import 'package:cs2_coach/site/site_phone.dart';
import 'package:cs2_coach/site/verdict.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

/// The longest session, coach/blocks.py BLOCK_MIN.
const siteSessionMax = 15;

/// Where the data is kept.
const siteKey = 'site_coach';

/// The coach in the page.
class SiteCoach {
  /// The data read with [read] and kept with [write]; [now] is the clock.
  new({required this.read, required this.write, this.now = DateTime.now}) {
    _data = _load();
  }

  /// The saved text, null on a first visit.
  final String? Function() read;

  /// Keeps the text.
  final void Function(String text) write;

  /// The clock.
  final DateTime Function() now;

  late Map<String, dynamic> _data;

  /// What the app's API talks to.
  late final http.Client client = MockClient(handle);

  Map<String, dynamic> _load() {
    final text = read();
    if (text != null) {
      try {
        final saved = jsonDecode(text);
        if (saved is Map<String, dynamic>) return saved;
      } on FormatException {
        // unreadable: start again from the sample
      }
    }
    return _sample();
  }

  // through JSON, so a first visit holds the same lists and maps a reload does:
  // the literal's narrower types refuse what an action adds
  Map<String, dynamic> _sample() =>
      jsonDecode(jsonEncode(sampleData(now()))) as Map<String, dynamic>;

  void _save() => write(jsonEncode(_data));

  List<Map<String, dynamic>> _list(String key) =>
      ((_data[key] ??= <Object?>[]) as List<dynamic>)
          .cast<Map<String, dynamic>>();

  /// The data as a backup file's text.
  String export() => const JsonEncoder.withIndent(' ').convert(_data);

  /// Replaces everything with a backup's [text]; [FormatException] when it is
  /// not one.
  void restore(String text) {
    final saved = jsonDecode(text);
    if (saved is! Map<String, dynamic> || saved['sessions'] is! List) {
      throw const FormatException('not a CS2 Coach backup');
    }
    _data = saved;
    _save();
  }

  /// Brings back the invented sample.
  void reset() {
    _data = _sample();
    _save();
  }

  /// Forgets everything; the plan starts today.
  void clear() {
    _data = {'start_date': isoDay(now())};
    _save();
  }

  /// Adds a match report `python -m coach.analyze DEMO` printed; [name] is
  /// its file's, [played] when it was. [FormatException] when it is not one.
  void addMatch(String name, String text, DateTime played) {
    final report = jsonDecode(text);
    if (report is! Map<String, dynamic> ||
        report['map'] is! String ||
        report['rounds'] is! num) {
      throw const FormatException('not a match report of coach.analyze');
    }
    final id = str(report['demo'] ?? name)
        .replaceFirst(RegExp(r'\.(dem|json)(\.bz2)?$'), '');
    final kept = {
      for (final MapEntry(:key, :value) in report.entries)
        // the map data is only for the PC's drills
        if (!const {'paths', 'lost_duels', 'throws'}.contains(key)) key: value,
      '_id': id.replaceAll(RegExp('[^A-Za-z0-9_-]'), '_'),
      '_date': isoDay(played),
    };
    final matches = _list('matches')
      ..removeWhere((m) => m['_id'] == kept['_id'])
      ..add(kept)
      ..sort((a, b) => str(a['_date']).compareTo(str(b['_date'])));
    _data['matches'] = matches;
    _save();
  }

  /// Answers one request.
  Future<http.Response> handle(http.Request request) async {
    final path = request.url.path;
    if (request.method == 'POST') {
      final body = obj(jsonDecode(request.body));
      final error = _act(path.replaceFirst('/api/', ''), body);
      if (error != null) return _json({'error': error}, 400);
      _save();
      return _json(const <String, Object?>{});
    }
    if (path == '/api/app/state') return _json(state());
    if (path == '/api/radar') {
      return _json(const {
        sandboxMap: {'pos_x': 0, 'pos_y': 1024, 'scale': 1},
      });
    }
    if (path == '/api/radar/$sandboxMap.png') {
      return http.Response.bytes(await sandboxRadar(), 200);
    }
    if (path == '/api/gamefacts') return _json(siteFacts());
    if (path == '/api/lineups') return _json(siteLineups());
    if (path == '/api/callouts') return _json(_calloutList());
    if (path == '/api/callouts/$sandboxMap') {
      return _json(ordered(_quiz(), _seconds));
    }
    if (path.startsWith('/api/replay/sample-')) {
      final id = path.split('/').last;
      for (final m in _list('matches')) {
        if (m['_id'] == id) return _json(sampleReplay(m));
      }
    }
    return _json({
      'error': path.startsWith('/api/replay/')
          ? 'No replay: map views need the demo on your PC.'
          : 'not here',
    }, 404);
  }

  http.Response _json(Object? body, [int status = 200]) => http.Response.bytes(
    utf8.encode(jsonEncode(body)),
    status,
    headers: const {'content-type': 'application/json; charset=utf-8'},
  );

  double get _seconds => now().millisecondsSinceEpoch / 1000;

  /// The body of `/api/app/state`.
  Map<String, Object?> state() {
    final plan = jsonDecode(planJson) as Map<String, dynamic>;
    final today = isoDay(now());
    plan['start_date'] = str(_data['start_date'] ?? today);
    plan['week_drills_h'] = obj(_data['week_drills_h']);
    return {
      'plan': plan,
      'sessions': [
        for (final (i, s) in _list('sessions').indexed) {...s, '_i': i},
      ]..sort((a, b) => str(a['date']).compareTo(str(b['date']))),
      'ratings': [
        for (final (i, r) in _list('ratings').indexed) {...r, '_i': i},
      ],
      'matches': [
        for (final m in _list('matches')) {...m, 'verdict': verdict(m)},
      ],
      'inputs': _list('inputs'),
      'targets': {
        'match': _targetsJson(matchTargets),
        'input': _targetsJson(inputTargets),
      },
      'today': today,
      'active': _live(today),
      'reviews': const <Object?>[],
      'match_reviews': _list('reviews'),
    };
  }

  Map<String, Object> _targetsJson(Map<String, (double, bool, String)> t) => {
    for (final MapEntry(:key, :value) in t.entries)
      key: {'target': value.$1, 'higher': value.$2, 'label': value.$3},
  };

  Map<String, Object?>? _live(String today) {
    final active = _data['active'];
    if (active is! Map<String, dynamic>) return null;
    final played = _seconds - num0(active['started']);
    final need = num0(active['need_min']);
    return {
      'drill': active['drill'],
      'started': active['started'],
      'date': today,
      'stage': 'run',
      'evidence': {
        'elapsed_s': played.round(),
        'active_min': double.parse((played / 60).toStringAsFixed(1)),
        'need_min': need,
        // the visitor times and logs their own session
        'ok_time': played / 60 >= need,
        'verified': true,
        'ask_score': true,
      },
    };
  }

  /// Does one action; the error to answer with, null when done.
  String? _act(String action, Map<String, dynamic> body) {
    switch (action) {
      case 'start':
        final drills = objs(
          (jsonDecode(planJson) as Map<String, dynamic>)['drills'],
        );
        final drill = drills.where((d) => d['id'] == body['drill']).firstOrNull;
        if (drill == null) return 'drill';
        if (_data['active'] != null) return 'busy';
        _data['active'] = {
          'drill': drill['id'],
          'started': _seconds,
          'need_min': min(int0(drill['minutes']), siteSessionMax),
          'day': body['day'],
        };
      case 'finish':
        final live = _live(isoDay(now()));
        final value = body['value'];
        if (live == null) return 'idle';
        if (value is! num) return 'score';
        final day = obj(_data['active'])['day'];
        _list('sessions').add({
          'drill': live['drill'],
          'date': live['date'],
          'value': value,
          'verified': true,
          if (day is String) 'for': day,
          'evidence': {
            'active_min': num0(obj(live['evidence'])['active_min']).round(),
          },
        });
        _data['active'] = null;
      case 'abort':
        _data['active'] = null;
      case 'rating':
        final rating = body['rating'];
        if (rating is! num || !(rating >= 0 && rating <= maxRating)) {
          return 'range';
        }
        _list('ratings')
          ..add({'date': body['date'], 'rating': body['rating']})
          ..sort((a, b) => str(a['date']).compareTo(str(b['date'])));
      case 'delete':
        final list = _list('${body['kind']}s');
        final i = int0(body['index'], -1);
        if (i < 0 || i >= list.length) return 'index';
        list.removeAt(i);
      case 'review':
        _list('reviews').add({
          for (final key in const [
            'match',
            'tick',
            'round',
            'date',
            'note',
            'seconds',
          ])
            key: body[key],
        });
      case 'settings':
        if (body['start_date'] case final String day) _data['start_date'] = day;
        if (body['week'] case final String week) {
          final weeks = Map<String, dynamic>.of(obj(_data['week_drills_h']));
          final hours = body['week_drills_h'];
          if (hours is num) {
            weeks[week] = {'h': hours, 'from': isoDay(now())};
          } else {
            weeks.remove(week);
          }
          _data['week_drills_h'] = weeks;
        }
      case 'callout':
        final quiz = answered(
          _quiz(),
          str(body['place']),
          right: body['right'] == true,
          at: num0(body['at']),
        );
        _data['cards'] = {
          for (final p in objs(quiz['places']))
            str(p['place']): {
              for (final key in const ['box', 'due', 'right', 'wrong'])
                key: p[key],
            },
        };
      case 'phone':
        break; // no lock here for its minutes to pay
      default:
        return 'This needs the coach on a PC.';
    }
    return null;
  }

  Map<String, dynamic> _quiz() {
    final cards = obj(_data['cards']);
    var answers = 0;
    final places = [
      for (final MapEntry(key: place, value: (name, l, t, r, b))
          in sandboxPlaces.entries)
        () {
          final card = obj(cards[place]);
          answers += int0(card['right']) + int0(card['wrong']);
          return <String, dynamic>{
            'place': place,
            'name': name,
            'pl': sandboxPolish[place],
            'polys': [
              {
                'pts': [
                  [l, t],
                  [r, t],
                  [r, b],
                  [l, b],
                ],
              },
            ],
            'box': int0(card['box']),
            'due': card['due'],
            'right': int0(card['right']),
            'wrong': int0(card['wrong']),
            'seen': 0,
          };
        }(),
    ];
    return {
      'map': sandboxMap,
      'known_at': 2,
      'intervals': const [600, 86400, 259200, 604800, 1814400],
      'miss_s': 300,
      'rev': '$answers-pl',
      'places': places,
    };
  }

  Map<String, Object> _calloutList() {
    final quiz = _quiz();
    final m = CalloutMap(
      sandboxMap,
      0,
      0,
      0,
      rev: str(quiz['rev']),
    ).counted(quiz, _seconds);
    return {
      'maps': [
        {
          'map': m.map,
          'total': m.total,
          'known': m.known,
          'due': m.due,
          'rev': m.rev,
        },
      ],
    };
  }
}
