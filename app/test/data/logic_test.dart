import 'package:cs2_coach/data/logic.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fixtures.dart';

Plan _plan() => CoachState.fromJson(stateJson()).plan;

void main() {
  test('days and dates', () {
    expect(isoFromDay(dayNumber('2026-12-16')), '2026-12-16');
    expect(dayNumber('1970-01-02'), 1);
  });

  test('the cycle and phase of a day', () {
    final c = cycleInfo(_plan(), '2027-01-06');
    expect(
      [c.started, c.daysToStart, c.day, c.cycle, c.cycleWeek],
      [true, 0, 22, 2, 0],
    );
    expect([c.weekStart, c.weekEnd], ['2027-01-04', '2027-01-10']); // Mon..Sun
    expect(c.week!.name, 'Drill week');
    expect([c.month, c.phase!.name], [1, 'Base']);
    expect(c.yearShare, closeTo(22 / 365, 1e-9));
    final before = cycleInfo(_plan(), '2026-12-10');
    expect([before.started, before.daysToStart, before.day], [false, 5, 0]);
    final late = cycleInfo(_plan(), '2028-06-01');
    expect([late.month, late.phase!.name, late.yearShare], [12, 'Push', 1]);
    final empty = cycleInfo(
      Plan.fromJson({'start_date': '2026-01-01'}),
      '2026-01-01',
    );
    expect([empty.week, empty.phase, empty.cycle], [null, null, 1]);
  });

  test("an open gate caps the week's games at the plan's hour", () {
    final json = stateJson();
    (json['plan'] as Map<String, dynamic>)['games_h_until_gates'] = 1;
    final p = CoachState.fromJson(json).plan;
    expect(gamesHours(p, const [], '2026-12-16'), 1);
    expect(gamesHours(_plan(), const [], '2026-12-16'), 3); // no cap
    final passed = [
      for (final d in ['strafe', 'dm', 'nades', 'peeks'])
        for (final day in ['2026-12-15', '2026-12-16'])
          Session(d, day, d == 'dm' || d == 'peeks' ? 30 : 1),
    ];
    expect(gamesHours(p, passed, '2026-12-16'), 3);
  });

  test('phases by month, the last when none covers it', () {
    final ps = [
      Phase.fromJson({'months': '2'}),
      Phase.fromJson({'months': 'x-'}),
    ];
    expect(phaseIndexForMonth(ps, 2), 0);
    expect(phaseIndexForMonth(ps, 9), 1);
  });

  test('gates pass after the streak', () {
    final p = _plan();
    Session s(String d, double v) => Session('dm', d, v);
    final g = gateStatus(p.drill('dm')!, [
      s('2026-12-17', 25),
      s('2026-12-15', 21),
      s('2026-12-16', 10),
      s('2026-12-18', 30),
    ], 2);
    expect(
      [g.streak, g.passedOn, g.passed, g.last, g.best],
      [2, '2026-12-18', true, 30, 30],
    );
    expect(g.sessions.first.date, '2026-12-15');
    final low = gateStatus(p.drill('strafe')!, [
      const Session('strafe', '1', 12),
      const Session('strafe', '2', 8),
    ], 2);
    expect([low.best, low.passed], [8, false]);
    final none = gateStatus(p.drill('strafe')!, const [], 2);
    expect([none.last, none.best], [null, null]);
  });

  test("a session that can't reach the gate neither passes nor breaks it", () {
    final p = _plan();
    Session s(String d, double v, [Object? countable]) => Session.fromJson({
      'drill': 'dm',
      'date': d,
      'value': v,
      'evidence': {
        'log': {'countable': countable},
      },
    });
    // a lineups session under 5 first throws (coach.nadescore, coach.today)
    final g = gateStatus(p.drill('dm')!, [
      s('2026-12-15', 25),
      s('2026-12-16', 0, false),
      s('2026-12-17', 25, true),
    ], 2);
    expect([g.streak, g.passed], [2, true]);
    final short = gateStatus(p.drill('dm')!, [
      s('2026-12-15', 25),
      s('2026-12-16', 30, false),
    ], 2);
    expect([short.streak, short.passed], [1, false]);
    expect(Session.fromJson({'evidence': 1}).gated, isTrue);
  });

  test("today's plan: exactly one drill, the open gates take turns", () {
    final p = _plan();
    final s = CoachState.fromJson(stateJson()).sessions;
    String on(String day) => todayPlan(p, s, day).single.drill.id;
    // dm passed (2 in a row >= 20): strafe, nades, peeks take turns
    expect(
      [for (var n = 15; n <= 18; n++) on('2026-12-$n')],
      ['strafe', 'nades', 'peeks', 'strafe'],
    );
    final today = todayPlan(p, s, '2026-12-16').single;
    expect([today.focus, today.maintenance, today.minutes], [true, false, 10]);
    // only the day's own drill does it (kuhy 2026-12-18: Saturday's Peek
    // your lost duels read done from a Rule DM session): not strafe or dm
    expect(today.done, isFalse);
    expect(todayPlan(p, s, '2026-12-17').single.done, isFalse);
    final warmPlan = Plan.fromJson({
      'start_date': '2026-12-15',
      'drills': [
        {...drillJson('flow'), 'warmup': true},
        drillJson('strafe'),
      ],
    });
    final warmOnly = todayPlan(warmPlan, [
      const Session('flow', '2026-12-15', 1),
      const Session('gone', '2026-12-15', 1),
    ], '2026-12-15');
    expect(warmOnly.single.done, isFalse);
    final allPassed = Plan.fromJson({
      'start_date': '2026-12-15',
      'drills': [drillJson('a', target: 0, higher: true)],
      'pass_streak': 1,
    });
    final kept = todayPlan(allPassed, [
      const Session('a', '2026-12-15', 1),
    ], '2026-12-15').single;
    expect([kept.focus, kept.maintenance], [false, true]);
    final warm = Plan.fromJson({
      'start_date': '2026-12-15',
      'drills': [
        {...drillJson('flow'), 'warmup': true},
        drillJson('strafe'),
      ],
    });
    expect(todayPlan(warm, const [], '2026-12-16').single.drill.id, 'strafe');
    final onlyWarm = Plan.fromJson({
      'start_date': '2026-12-15',
      'drills': [
        {...drillJson('flow'), 'warmup': true},
      ],
    });
    expect(todayPlan(onlyWarm, const [], '2026-12-15'), isEmpty);
  });

  test('a drill swapped in or out from a day leaves the days before it', () {
    // kuhy, 2026-12-18: lineups and utility give way to smokes from 12-19
    final p = Plan.fromJson({
      'start_date': '2026-12-15',
      'drills': [
        {...drillJson('nades'), 'until': '2026-12-18'},
        {...drillJson('smokes'), 'from': '2026-12-19'},
      ],
    });
    String on(String day) => todayPlan(p, const [], day).single.drill.id;
    expect([on('2026-12-18'), on('2026-12-19')], ['nades', 'smokes']);
  });

  test('the day sets the minutes: weekend longest, Tue-Thu shortest', () {
    final p = Plan.fromJson({
      'start_date': '2026-12-15',
      'drills': [drillJson('a')],
      'day_minutes': [50, 25, 25, 25, 50, 90, 90],
    });
    int mins(String day) => todayPlan(p, const [], day).single.minutes;
    // 2026-12-15 is a Tuesday
    expect(
      [for (var n = 15; n <= 21; n++) mins('2026-12-$n')],
      [25, 25, 25, 50, 90, 90, 50],
    );
    final short = Plan.fromJson({
      'start_date': '2026-12-15',
      'drills': [drillJson('a')],
      'day_minutes': [50],
    });
    expect(todayPlan(short, const [], '2026-12-15').single.minutes, 10);
  });

  test('7 drills in turn: each lap moves on a day', () {
    final p = Plan.fromJson({
      'start_date': '2026-12-15',
      'drills': [for (var i = 0; i < 7; i++) drillJson('d$i')],
    });
    String on(int n) => todayPlan(
      p,
      const [],
      isoFromDay(dayNumber('2026-12-15') + n),
    ).single.drill.id;
    expect(
      [for (var n = 0; n < 7; n++) on(n)],
      [for (var i = 0; i < 7; i++) 'd$i'],
    );
    expect(
      [for (var n = 7; n < 14; n++) on(n)],
      [for (var i = 1; i < 8; i++) 'd${i % 7}'],
    );
  });

  test('a weekly drill keeps its day and minutes; 6 others take turns', () {
    final p = Plan.fromJson({
      'start_date': '2026-12-15',
      'day_minutes': [50, 25, 25, 25, 50, 90, 60],
      'drills': [
        for (var i = 0; i < 6; i++) drillJson('d$i'),
        {
          ...drillJson('dm'),
          'weekly': {'weekday': 6, 'minutes': 90},
        },
      ],
    });
    TodayItem on(String day) => todayPlan(p, const [], day).single;
    // 2026-12-20 and 27 are Sundays
    for (final sun in ['2026-12-20', '2026-12-27']) {
      expect((on(sun).drill.id, on(sun).minutes), ('dm', 90));
    }
    expect(
      [
        for (final n in [15, 16, 17, 18, 19, 21]) on('2026-12-$n').drill.id,
      ],
      ['d0', 'd1', 'd2', 'd3', 'd4', 'd5'],
    );
    expect(
      [
        for (final n in [22, 23, 24, 25, 26, 28]) on('2026-12-$n').drill.id,
      ],
      ['d1', 'd2', 'd3', 'd4', 'd5', 'd0'],
    );
    expect(p.drill('d0')!.weeklyDay, isNull);
    expect(rotationIndex('2026-12-15', '2026-12-14', {6}), 0);
    final only = Plan.fromJson({
      'start_date': '2026-12-15',
      'drills': [
        {
          ...drillJson('dm'),
          'weekly': {'weekday': 6, 'minutes': 90},
        },
      ],
    });
    expect(todayPlan(only, const [], '2026-12-21'), isEmpty);
  });

  test(
    'minutes over a day\'s cap fill the days after it (kuhy 2026-12-21)',
    () {
      // m: 25 played on a 10' day; n: its first part's 3; q: merged o's 4
      final p = Plan.fromJson({
        'start_date': '2026-12-15',
        'day_minutes': [10, 10, 10, 10, 10, 10, 10],
        'drills': [
          {
            ...drillJson('m'),
            'weekly': {'weekday': 0},
          },
          {
            ...drillJson('n'),
            'weekly': {'weekday': 1, 'from': '2026-12-22'},
            'lead_in': 'p',
          },
          {...drillJson('p'), 'warmup': true},
          {
            ...drillJson('q'),
            'weekly': {'weekday': 2},
          },
          {...drillJson('o'), 'until': '2026-12-20', 'merged_into': 'q'},
        ],
      });
      final played = {
        '2026-12-21': {'m': 25, 'p': 3},
        '2026-12-22': {'o': 4},
      };
      final got = [
        for (final n in [21, 22, 23])
          todayPlan(p, const [], '2026-12-$n', played: played).single,
      ];
      expect(
        [for (final i in got) (i.drill.id, i.played)],
        [('m', 10), ('n', 10), ('q', 10)],
      );
    },
  );

  test('a day played ahead for keeps its drill (kuhy 2026-12-19)', () {
    final p = Plan.fromJson({
      'start_date': '2026-12-15',
      'drills': [
        for (var i = 0; i < 4; i++) drillJson('d$i'),
        {
          ...drillJson('dm'),
          'weekly': {'weekday': 6, 'minutes': 90},
        },
        {...drillJson('new'), 'from': '2026-12-19'},
      ],
    });
    Session ahead(String d, String date, [String forDay = '']) =>
        Session(d, date, 1, forDay: forDay);
    // 2026-12-19 is a Saturday: the new drill's first turn
    expect(todayPlan(p, const [], '2026-12-19').single.drill.id, 'new');
    final s = [
      ahead('d1', '2026-12-17', '2026-12-19'),
      ahead('d0', '2026-12-18', '2026-12-19'),
      ahead('d0', '2026-12-18', '2026-12-20'),
      ahead('d0', '2026-12-19'),
    ];
    final sat = todayPlan(
      p,
      s,
      '2026-12-19',
      played: {
        '2026-12-19': {'d0': 85},
      },
    ).single;
    expect((sat.drill.id, sat.minutes, sat.drilled), ('d0', 0, true));
    expect(todayPlan(p, s, '2026-12-20').single.drill.id, 'dm');
    final gone = [
      for (final d in ['dm', 'nades']) ahead(d, '2026-12-18', '2026-12-19'),
    ];
    expect(todayPlan(p, gone, '2026-12-19').single.drill.id, 'new');
  });

  test('minutes short sessions paid for a day come off it', () {
    final p = Plan.fromJson({
      'start_date': '2026-12-15',
      'drills': [
        drillJson('a'),
        {
          ...drillJson('dm'),
          'weekly': {'weekday': 6, 'minutes': 90},
        },
      ],
    });
    // kuhy: Rule DM 90′ played ahead for Sunday, 44 of them: 46′ left; 88: 2′ (no floor)
    for (final (paid, left) in [(0, 90), (44, 46), (88, 2)]) {
      final it = todayPlan(
        p,
        const [],
        '2026-12-20',
        played: {
          '2026-12-20': {'dm': paid, 'a': 30},
          '2026-12-22': {'dm': 50},
        },
      ).single;
      expect((it.minutes, it.played), (left, paid));
    }
    final ahead = aheadPlan(
      p,
      const [],
      '2026-12-17',
      played: {
        '2026-12-20': {'dm': 44},
      },
    );
    expect(ahead.firstWhere((d) => d.$1 == '2026-12-20').$2.single.minutes, 46);
  });

  test('play ahead: a session counts on its plan day, all next days list', () {
    final daily = Plan.fromJson({
      'start_date': '2026-12-15',
      'drills': [drillJson('a')],
    });
    final s = [
      Session.fromJson({
        'drill': 'a',
        'date': '2026-12-15',
        'for': '2026-12-16',
      }),
    ];
    expect(s.single.planDay, '2026-12-16');
    // the session alone is not done (kuhy 2026-12-18: "is it DONE or is it
    // 88/90 with 2 minutes remaining?"); 20 minutes this week: the 15th's
    // 10, then the 16th's
    final p16 = {
      '2026-12-16': {'a': 20},
    };
    expect(todayPlan(daily, s, '2026-12-16').single.done, isFalse);
    expect(todayPlan(daily, s, '2026-12-16', played: p16).single.done, isTrue);
    // the 16th is done, still listed (kuhy 2026-12-18: "a checkmark")
    final ahead = aheadPlan(daily, s, '2026-12-15', played: p16);
    expect(ahead.map((d) => d.$1), [
      for (var n = 16; n <= 21; n++) '2026-12-$n',
    ]);
    expect(
      (ahead.first.$2.single.done, ahead[1].$2.single.done),
      (true, false),
    );
    // the lock still wants 130 for the 16th: played ahead, not done there
    final owed = {'2026-12-16': 130};
    final played = todayPlan(
      daily,
      s,
      '2026-12-16',
      owed: owed,
      played: p16,
    ).single;
    expect((played.done, played.owed), (false, 130));
    // kuhy 2026-12-29: "daily limit shows cs2 coach done but the coach itself
    // still shows 30 minutes": the lock's bank paid the day, the drill is left
    for (final (owed, done) in [
      ({'2026-12-18': 0}, true),
      ({'2026-12-18': 5}, false),
      (<String, int>{}, false),
    ]) {
      final it = todayPlan(daily, s, '2026-12-18', owed: owed).single;
      expect((it.done, it.drilled), (done, false), reason: '$owed');
    }
    // kuhy 2026-12-18: Rule DM 88′ played for Sunday, the lock still wants
    // 130 there: drilled, its full minutes kept for "90/90′ done"
    final sun = todayPlan(
      daily,
      s,
      '2026-12-16',
      owed: owed,
      played: {
        '2026-12-16': {'a': 88},
      },
    ).single;
    expect(
      (sun.drilled, sun.done, sun.owed, sun.played, sun.full),
      (true, false, 130, 10, 10),
    );
    expect(
      todayPlan(daily, s, '2026-12-17', owed: owed).single.drilled,
      isFalse,
    );
    final ahead2 = aheadPlan(
      daily,
      s,
      '2026-12-15',
      owed: owed,
      played: p16,
    ).first;
    expect((ahead2.$1, ahead2.$2.single.drilled), ('2026-12-16', true));
    final off = Plan.fromJson({
      'start_date': '2026-12-15',
      'drills': [
        drillJson('a'),
        {...drillJson('b'), 'daily': false, 'off': 'retired'},
      ],
    });
    expect(todayPlan(off, s, '2026-12-15').map((i) => i.drill.id), ['a']);
  });
}
