/// Invented history for the browser version: what a visitor sees first.
/// Everything is dated back from today.
library;

import 'dart:math' as math;

import 'package:cs2_coach/site/sandbox_map.dart';

/// `yyyy-MM-dd` of [d].
String isoDay(DateTime d) =>
    '${d.year}-${'${d.month}'.padLeft(2, '0')}-${'${d.day}'.padLeft(2, '0')}';

String _ago(DateTime now, int days) =>
    isoDay(DateTime(now.year, now.month, now.day - days));

/// The saved data of a first visit: two weeks of practice and four matches.
Map<String, dynamic> sampleData(DateTime now) => {
  'start_date': _ago(now, 15),
  'sessions': [
    for (var day = 14; day >= 1; day--)
      for (final (i, (drill, base, step)) in const [
        ('flow', 52.0, 1.5),
        ('strafe', 26.0, -1.1),
        ('dm', 19.0, 0.6),
        ('xhair', 9.0, -0.3),
      ].indexed)
        if ((day + i) % 3 != 0)
          {
            'drill': drill,
            'date': _ago(now, day),
            'value': (base + step * (14 - day) + (day * 7 + i) % 5 - 2)
                .roundToDouble(),
            'verified': true,
            'evidence': {'active_min': 10},
          },
  ],
  'ratings': [
    for (final (days, rating) in const [(15, 7240), (8, 7815), (1, 8390)])
      {'date': _ago(now, days), 'rating': rating},
  ],
  'inputs': [
    for (var day = 8; day >= 1; day--)
      {
        '_id': 'input-$day',
        '_date': _ago(now, day),
        'first_shots': 90 + day * 3,
        'still_pct': 72 + (8 - day) * 2,
        'moving_pct': 28 - (8 - day) * 2,
        'counter_pct': 0,
        'release_pct': 0,
        'counter_of_moving_stops_pct': 38 + (8 - day) * 4,
        'median_stop_to_shot_ms': 180 - (8 - day) * 8,
      },
  ],
  'matches': [
    for (final (i, m) in _matches.indexed)
      {...m, '_id': 'sample-$i', '_date': _ago(now, 10 - i * 3)},
  ],
  'reviews': <Object?>[],
};

Map<String, Object> _match({
  required (int, int, int) kda,
  required (int, int) openings,
  required double adr,
  required double moving,
  required double util,
  required Map<String, int> died,
  required List<(int, String, String)> flagged,
}) {
  final (k, d, a) = kda;
  final (won, lost) = openings;
  return {
    'map': sandboxMap,
    'rounds': 21,
    'minutes': 36,
    'kills': k,
    'deaths': d,
    'assists': a,
    'kd': double.parse((k / d).toStringAsFixed(2)),
    'adr': adr,
    'hs_pct': 41 + k % 9,
    'opening_win': won,
    'opening_loss': lost,
    'opening_win_pct': (100 * won / (won + lost)).roundToDouble(),
    'trade_kills': a % 4 + 1,
    'deaths_traded_pct': 30 + a * 4,
    'untraded_deaths_with_team': d ~/ 4,
    'isolated_deaths': d ~/ 5,
    'shots': k * 14,
    'moving_shots_pct': moving + 9,
    'first_shots': k * 3,
    'moving_first_shots_pct': moving,
    'util_dmg_per_round': util,
    'enemies_flashed_per_round': util / 20,
    'team_flashes': d % 3,
    'death_places': died,
    'flagged_rounds': [
      for (final (round, place, why) in flagged)
        {
          'round': round,
          'tick': tickOf(round, flagSecond),
          'place': place,
          'why': why,
          'cmd': 'demo_gototick ${tickOf(round, flagSecond)}',
        },
    ],
  };
}

/// Where in its round a flagged moment is, in seconds.
const flagSecond = 22;

/// The demo tick at [second] of [round].
int tickOf(int round, int second) => round * 6000 + second * 64;

final List<Map<String, Object>> _matches = [
  _match(
    kda: (14, 18, 3),
    openings: (2, 5),
    adr: 68.4,
    moving: 34,
    util: 2.8,
    died: {'Middle': 6, 'A Site': 4, 'Tunnels': 3},
    flagged: [
      (3, 'Middle', 'lost the opening duel'),
      (11, 'A Site', 'died alone'),
      (17, 'Tunnels', 'shot while moving'),
    ],
  ),
  _match(
    kda: (19, 15, 5),
    openings: (4, 4),
    adr: 84.1,
    moving: 25,
    util: 4.9,
    died: {'Long Hall': 4, 'Middle': 3, 'Market': 2},
    flagged: [
      (6, 'Long Hall', 'died with a full team near'),
      (14, 'Market', 'lost the opening duel'),
    ],
  ),
  _match(
    kda: (12, 17, 6),
    openings: (1, 4),
    adr: 63.7,
    moving: 29,
    util: 7.2,
    died: {'B Site': 5, 'Window': 4, 'Stairs': 2},
    flagged: [
      (2, 'B Site', 'lost the opening duel'),
      (9, 'Window', 'peeked the same angle twice'),
    ],
  ),
  _match(
    kda: (22, 14, 4),
    openings: (6, 3),
    adr: 96.3,
    moving: 17,
    util: 6.8,
    died: {'Balcony': 3, 'Fountain': 3, 'A Site': 2},
    flagged: [(12, 'Balcony', 'died alone')],
  ),
];

const _names = [
  'You', 'Borsuk', 'Kestrel', 'Mango', 'Pixel', //
  'Rook', 'Sable', 'Tofu', 'Vector', 'Wren',
];

/// A match report's flagged places, keyed by their display name.
String _key(String name) =>
    sandboxPlaces.entries.firstWhere((e) => e.value.$1 == name).key;

/// The invented replay of a sample [match]: its flagged rounds, each player
/// walking the map's ways, you dying at the flagged place.
Map<String, Object?> sampleReplay(Map<String, dynamic> match) {
  const step = 0.25;
  const seconds = 40;
  final flagged = (match['flagged_rounds'] as List<dynamic>)
      .cast<Map<String, dynamic>>();
  final rounds = <Map<String, Object?>>[];
  for (final f in flagged) {
    final round = f['round'] as int;
    final random = math.Random(round * 31 + (match['kills'] as num).toInt());
    final died = _key(f['place'] as String);
    final paths = [
      for (var p = 0; p < 10; p++)
        _walk(random, p < 5 ? 'CTSpawn' : 'TSpawn', p == 0 ? died : null),
    ];
    // (second, killer, victim)
    final kills = [
      (14, 2, 7),
      (flagSecond, 6, 0),
      (27, 3, 6),
      (31, 8, 1),
      (35, 2, 8),
    ];
    final dead = {for (final (t, _, v) in kills) v: t};
    (double, double) at(int p, double t) {
      final path = paths[p];
      final until = math.min(t, (dead[p] ?? seconds).toDouble());
      final along = (until / flagSecond).clamp(0, 1) * (path.length - 1);
      final i = math.min(along.floor(), path.length - 2);
      final (ax, ay) = centre(path[i]);
      final (bx, by) = centre(path[i + 1]);
      final part = along - i;
      return (
        ax + (bx - ax) * part + (p % 5 - 2) * 14,
        ay + (by - ay) * part + (p % 3 - 1) * 14,
      );
    }

    List<double> world(int p, double t) {
      final (x, y) = at(p, t);
      return [x, 1024 - y, 0];
    }

    double yaw(int p, double t) {
      final (ax, ay) = at(p, t);
      final (bx, by) = at(p, t + 1);
      return math.atan2(ay - by, bx - ax) * 180 / math.pi;
    }

    rounds.add({
      'round': round,
      'side': 'CT',
      'winner': round.isEven ? 'CT' : 'T',
      'len_s': seconds,
      'tick0': round * 6000,
      'teams': {for (var p = 0; p < 10; p++) 'p$p': p < 5 ? 'CT' : 'T'},
      'pos': {
        for (var p = 0; p < 10; p++)
          'p$p': [
            for (var s = 0; s <= seconds / step; s++)
              [
                ...world(p, s * step),
                yaw(p, s * step),
                if (s * step >= (dead[p] ?? 999)) 0 else 100,
              ],
          ],
      },
      'kills': [
        for (final (t, k, v) in kills)
          {
            't': t,
            'killer': 'p$k',
            'victim': 'p$v',
            'weapon': k < 5 ? 'm4a1' : 'ak47',
            'hs': t.isEven,
            'k': world(k, t.toDouble()),
            'v': world(v, t.toDouble()),
          },
      ],
      'nades': [
        for (final (t, kind, p, place) in const [
          (8, 'smoke', 7, 'Middle'),
          (18, 'flash', 2, 'Window'),
        ])
          {
            't': t,
            'kind': kind,
            'by': 'p$p',
            'at': [centre(place).$1, 1024 - centre(place).$2, 0],
          },
      ],
      'bomb': <Object?>[],
    });
  }
  return {
    'map': sandboxMap,
    'player': 'p0',
    'step_s': step,
    'players': {
      for (var p = 0; p < 10; p++) 'p$p': {'name': _names[p]},
    },
    'rounds': rounds,
  };
}

/// A walk of at least two places from [from]; to [to] when it is given.
List<String> _walk(math.Random random, String from, String? to) {
  List<String> next(String place) => [
    for (final (a, b) in sandboxWays)
      if (a == place) b else if (b == place) a,
  ];
  if (to != null) {
    // the shortest way there
    final queue = [
      [from],
    ];
    final seen = {from};
    while (queue.isNotEmpty) {
      final path = queue.removeAt(0);
      if (path.last == to) return path.length > 1 ? path : [from, from];
      for (final n in next(path.last)) {
        if (seen.add(n)) queue.add([...path, n]);
      }
    }
  }
  final path = [from];
  while (path.length < 5) {
    final options = next(path.last);
    path.add(options[random.nextInt(options.length)]);
  }
  return path;
}
