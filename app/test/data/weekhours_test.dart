// The twin of tests/test_weekhours.py: the same cases, the same minutes.
import 'package:cs2_coach/data/logic.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/data/weekfill.dart';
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
    expect(
      (c.started, c.weekStart, c.weekEnd),
      (false, '2026-12-14', '2026-12-20'),
    );
    expect(
      weekTarget(_plan({'cycle_weeks': <Object>[]}), const [], _week[3]),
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

  test("deal gives out exactly the lock's count", () {
    // kuhy, 2026-12-30: "thats 323 minutes ... but 8.6 - 1.9 is 6.7 (!!!)"
    const days = [
      ('thu', 38, false),
      ('fri', 76, false),
      ('sat', 124, false),
      ('sun', 85, false),
    ];
    expect(deal(days, 339, exact: true).values, [38, 76, 124, 101]);
    expect(deal(days, 339, exact: false).values, [38, 76, 124, 85]);
    expect(deal(days, 100, exact: true).values, [38, 62, 0, 0]);
    // Rule DM's own 90' first, never cut nor raised
    const own = [('sat', 100, false), ('sun', 90, true)];
    expect(deal(own, 150, exact: true), {'sat': 60, 'sun': 90});
    expect(deal(own, 40, exact: true), {'sat': 0, 'sun': 90});
    const drilled = [('sat', 100, false), ('sun', 0, false)];
    expect(deal(drilled, 130, exact: true), {'sat': 130, 'sun': 0});
    expect(deal(const [('sun', 0, false)], 9, exact: true), {'sun': 0});
    expect(deal(const [], 9, exact: true), isEmpty);
  });

  test('the days ahead add up to what the lock still wants', () {
    final p = _plan({
      'drills': [for (final x in 'abcdefgh'.split('')) _drill(x)],
    });
    final wed = _week[2];
    // Wednesday: paid by the bank, so not in the sum
    final owed = {for (final d in _week.sublist(3)) d: 50, wed: 0};
    TodayItem on(String day, int left) => todayPlan(
      p,
      const [],
      day,
      owed: owed,
      left: {wed: left},
      now: wed,
    ).single;
    for (final left in [333, 200, 10]) {
      expect(on(wed, left).done, isTrue);
      final gone = missedPlan(
        p,
        const [],
        wed,
        owed: owed,
        played: const {},
        left: {wed: left},
      );
      expect(
        _sum([
          for (final d in _week.sublist(3)) on(d, left).minutes,
          for (final (_, m) in gone.values) m,
        ]),
        left,
      );
    }
    // next week's days read its own Monday's count
    final monday = dayNumber('2026-12-21');
    expect(
      _sum([
        for (var k = 0; k < 7; k++)
          todayPlan(
            p,
            const [],
            isoFromDay(monday + k),
            left: {wed: 1, '2026-12-21': 321},
            now: wed,
          ).single.minutes,
      ]),
      321,
    );
  });

  test('what the lock wants over the open days is the drills missed', () {
    // kuhy, 2026-12-30: "sunday ... 77' minutes of rule deathmatch (why? ...)
    // even though I ALREADY did 101": 54 were Tuesday's and Wednesday's drills
    expect(missed(const [('tue', 38), ('wed', 39), ('thu', 38)], 54), {
      'tue': 38,
      'wed': 16,
      'thu': 0,
    });
    expect(missed(const [('tue', 38)], -5), {'tue': 0});
    expect(missed(const [], 9), isEmpty);
    final off = _plan({'cycle_weeks': <Object>[]});
    expect(
      missedPlan(
        off,
        const [],
        _week[2],
        owed: const {},
        played: const {},
        left: const {},
      ),
      isEmpty,
    );
  });

  test('a begun drill keeps its rest, a day done in full never grows', () {
    // kuhy, 2026-12-30: "I am pretty sure i did counter strafe": it asked 16 of
    // its minutes, he played them, and the bank paying Friday opened it again
    const names = ['a', 'b', 'c', 'd', 'e', 'f', 'g'];
    Plan plan(Map<String, int> excused) => _plan({
      'drills': [
        for (final (k, x) in names.indexed)
          _drill(x, {
            'weekly': {'weekday': k},
          }),
      ],
      'excused': excused,
    });
    final [_, _, wed, thu, fri, sat, sun] = _week;
    int full(int k) =>
        fillWeek(plan(const {}), const [], wed, const {})[_week[k]]!.$2;
    final cut = {wed: full(2) - 16};
    final p = plan(cut);
    expect(
      [
        for (final n in [0, 2, 20]) excuse(p, wed, full(2), n),
      ],
      [full(2), 16, 20],
    );
    final played = {
      wed: {'b': full(1) - 13, 'c': 16},
      fri: {'e': full(4) - 23},
    };
    final owed = {wed: 0, thu: 0, fri: 0, sat: 99, sun: 99};
    final left = {wed: full(5) + full(6) + 13 + 23};
    Map<String, int> gone(Plan p) => {
      for (final MapEntry(:key, :value) in missedPlan(
        p,
        const [],
        wed,
        owed: owed,
        played: played,
        left: left,
      ).entries)
        if (key.compareTo(sun) <= 0) key: value.$2,
    };
    expect(gone(p), {_week[1]: 13, fri: 23});
    final it = todayPlan(
      p,
      const [],
      wed,
      owed: owed,
      played: played,
      left: left,
      now: wed,
    ).single;
    expect((it.played, it.full, it.minutes, it.drilled), (16, 16, 0, true));
  });

  test('today drilled, the lock still wanting minutes: the drill missed', () {
    final p = _plan({
      'drills': [for (final x in 'abcdefgh'.split('')) _drill(x)],
    });
    final wed = _week[2];
    final ids = [for (final d in _week) pickDrill(p, const [], d)!.$1.id];
    final full = _minutes(p);
    final rest = _sum(full.sublist(3));
    TodayItem on(String day, int owed, int over, [int extra = 0]) => todayPlan(
      p,
      const [],
      day,
      owed: {wed: owed},
      played: {
        _week[0]: {ids[0]: full[0]},
        wed: {ids[2]: full[2], ids[1]: extra},
      },
      left: {wed: rest + over},
      now: wed,
    ).single;
    final it = on(wed, 30, 20); // Tuesday's drill, what the week still wants
    expect((it.drill.id, it.minutes, it.played), (ids[1], 20, 0));
    expect((it.full, it.owed), (full[1], 30));
    expect((it.drilled, it.done), (false, false));
    expect(on(wed, 5, 20).minutes, 5); // never more than the lock wants today
    final part = on(wed, 30, 12, 8);
    expect((part.drill.id, part.minutes, part.played), (ids[1], 12, 8));
    // paid: no other drill; nothing missed: only a match pays the rest
    for (final own in [on(wed, 0, 20), on(wed, 30, 0)]) {
      expect((own.drill.id, own.drilled), (ids[2], true));
    }
    expect(on(_week[1], 30, 20).drill.id, ids[1]);
    expect(on(_week[3], 30, 20).drill.id, ids[3]);
  });
}
