// The twin of tests/test_weekhours.py: the same cases, the same minutes.
import 'package:cs2_coach/data/logic.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/data/weekhours.dart';
import 'package:flutter_test/flutter_test.dart';

Map<String, dynamic> _drill(String id, [Map<String, dynamic> o = const {}]) => {
  'id': id,
  'name': id,
  'minutes': 10,
  'target': 10,
  'higher': true,
  ...o,
};

Plan _plan([Map<String, dynamic> o = const {}]) => Plan.fromJson({
  'start_date': '2026-12-14',
  'pass_streak': 3,
  'games_h_until_gates': 1,
  'day_minutes': [50, 25, 25, 25, 50, 90, 90],
  'cycle_weeks': [
    {'name': 'Drill week', 'drills_h': 6, 'games_h': 3},
  ],
  'drills': [
    for (final x in 'abcdefgh'.split('')) _drill(x),
    _drill('dm', {
      'weekly': {'weekday': 6, 'minutes': 90},
    }),
  ],
  ...o,
});

final _week = [
  for (var k = 0; k < 7; k++) isoFromDay(dayNumber('2026-12-14') + k),
];

List<int> _minutes(Plan p) => [
  for (final d in _week) pickDrill(p, const [], d)!.$2,
];

int _sum(List<int> v) => v.fold(0, (a, b) => a + b);

void main() {
  test('the days add up to the week\'s drill hours', () {
    final got = _minutes(_plan());
    expect((_sum(got), got[6], got[5], got[1]), (480, 90, 132, 36));
    expect(drillMinutes(_plan(), const [], _week[0]), 480);
  });

  test('his hours for the week move every day', () {
    for (final (h, total) in [(6, 360), (9, 540), (1, 90)]) {
      final got = _minutes(
        _plan({
          'week_drills_h': {'2026-12-14': h},
        }),
      );
      expect((_sum(got), got[6]), (total, 90));
    }
    final other = _plan({
      'week_drills_h': {'2026-12-21': 9},
    });
    expect(_minutes(other), _minutes(_plan()));
  });

  test('a week without drill hours keeps day_minutes', () {
    final p = _plan({
      'cycle_weeks': [
        {'name': 'Drill week'},
      ],
    });
    expect(_minutes(_plan({'cycle_weeks': <Object>[]})), [
      50,
      25,
      25,
      25,
      50,
      90,
      90,
    ]);
    expect(
      drillMinutes(_plan({'cycle_weeks': <Object>[]}), const [], _week[0]),
      isNull,
    );
    expect(_sum(_minutes(p)), 90); // a week of 0 h: Rule DM keeps its 90'
    expect(spread([0, 0], 30), [0, 0]);
    expect(
      _minutes(
        _plan({
          'day_minutes': [50],
        }),
      ),
      everyElement(isA<int>()),
    );
  });

  test('hours set mid-week change only that day on', () {
    final before = _minutes(_plan());
    for (final (h, total) in [(9, 540), (6, 360)]) {
      final got = _minutes(
        _plan({
          'week_drills_h': {
            '2026-12-14': {'h': h, 'from': '2026-12-19'},
          },
        }),
      );
      expect(got.sublist(0, 5), before.sublist(0, 5));
      expect((_sum(got), got[6]), (total, 90));
    }
    final one = _minutes(
      _plan({
        'week_drills_h': {
          '2026-12-14': {'h': 1, 'from': '2026-12-19'},
        },
      }),
    );
    expect(one.sublist(5), [0, 90]);
    final early = _plan({
      'week_drills_h': {
        '2026-12-14': {'h': 7, 'from': '2026-12-01'},
      },
    });
    expect(weekSetting(early, _week[2]), (7.0, '2026-12-14'));
    expect(
      weekSetting(
        _plan({
          'week_drills_h': {'2026-12-14': 7},
        }),
        _week[2],
      ),
      (7.0, '2026-12-14'),
    );
    final bare = _plan({
      'cycle_weeks': [
        {'name': 'Drill week'},
      ],
      'week_drills_h': {
        '2026-12-14': {'h': 9, 'from': '2026-12-19'},
      },
    });
    expect(_sum(_minutes(bare)), 540);
  });

  test('a day played ahead swaps with the turn it took', () {
    final p = _plan({
      'drills': [for (final x in 'abcdefgh'.split('')) _drill(x)],
    });
    final days = [
      for (var k = 0; k < 4; k++) isoFromDay(dayNumber('2026-12-21') + k),
    ];
    List<String> on(List<Session> s) => [
      for (final d in days) pickDrill(p, s, d)!.$1.id,
    ];
    final before = on(const []);
    final next = before[1];
    expect(on([Session(next, '2026-12-19', 0, forDay: '2026-12-21')]), [
      next,
      before[0],
      ...before.sublist(2),
    ]);
    expect(
      on([
        Session(before[0], '2026-12-19', 0, forDay: '2026-12-21'),
        const Session('zz', '2026-12-19', 0, forDay: '2026-12-22'),
      ]),
      before,
    );
  });

  test('the week runs monday to sunday whatever day the plan starts', () {
    // kuhy, 2026-12-19: "If I started it on ... Tuesday count monday as if
    // it was done"
    final p = _plan({'start_date': '2026-12-15'});
    expect(weekDays(p, '2026-12-20'), _week);
    expect(weekDays(p, '2026-12-21').first, '2026-12-21');
    expect(pickDrill(p, const [], _week[0]), isNull);
    expect([
      for (final d in _week.sublist(0, 6)) dayMinutesOf(p, const [], d),
    ], _minutes(_plan()).sublist(0, 6));
    expect(weekTarget(p, const [], _week[3]), 480 - 74);
    expect(weekTarget(_plan(), const [], _week[3]), 480);
    final c = cycleInfo(p, _week[0]);
    expect((c.started, c.weekStart, c.weekEnd), (
      false,
      '2026-12-14',
      '2026-12-20',
    ));
    expect(
      weekTarget(
        _plan({'cycle_weeks': <Object>[]}),
        const [],
        _week[3],
      ),
      isNull,
    );
  });

  test('the days left never ask more than the week still misses', () {
    // kuhy, 2026-12-19: "I have 7.3/8 hr done so I am missing ... 42
    // minutes in total ... tomorrow play ahead shows 0 minutes left"
    final p = _plan();
    final sat = _week[5];
    final played = {
      '2026-12-14': {'zz': 300, 'match': 60},
      sat: {pickDrill(p, const [], sat)!.$1.id: 20},
    };
    final it = todayPlan(p, const [], sat, played: played, now: sat).single;
    expect((it.minutes, it.played, it.full), (480 - 320 - 90, 20, 132));
    expect(
      todayPlan(p, const [], _week[6], played: played, now: sat).single.minutes,
      90,
    );
    played['2026-12-14']!['zz'] = 400;
    final fri = todayPlan(p, const [], sat, played: played, now: _week[4]);
    expect((fri.single.minutes, fri.single.drilled), (0, true));
    expect(
      todayPlan(p, const [], _week[4], played: played, now: sat).single.minutes,
      74,
    );
    expect(weekPlayed(p, sat, played), 420);
  });
}
