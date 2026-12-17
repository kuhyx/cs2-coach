import 'package:cs2_coach/data/logic.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fixtures.dart';

Plan _plan() => CoachState.fromJson(stateJson()).plan;

MatchSummary _m(Map<String, dynamic> raw) => MatchSummary(raw);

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
    expect([c.weekStart, c.weekEnd], ['2027-01-05', '2027-01-11']);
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

  test("today's plan: dailies, the rotating drill, the focus", () {
    final p = _plan();
    final s = CoachState.fromJson(stateJson()).sessions;
    final items = todayPlan(p, s, '2026-12-16');
    expect(items.map((i) => i.drill.id), ['strafe', 'dm', 'peeks']);
    expect(items.map((i) => i.done), [true, true, false]);
    expect(items.first.focus, isTrue);
    final passed = todayPlan(p, [
      const Session('strafe', '2026-12-14', 5),
      const Session('strafe', '2026-12-15', 5),
    ], '2026-12-15');
    final strafe = passed.first;
    expect(
      [strafe.maintenance, strafe.minutes, strafe.focus],
      [true, 5, false],
    );
    expect(passed.map((i) => i.drill.id), ['strafe', 'dm', 'nades']);
    expect(passed[1].focus, isTrue);
    final allDaily = Plan.fromJson({
      'start_date': '2026-12-15',
      'drills': [drillJson('a', target: 0, higher: true)],
      'pass_streak': 1,
    });
    final done = todayPlan(allDaily, [
      const Session('a', '2026-12-15', 1),
    ], '2026-12-15');
    expect([done.single.focus, done.single.maintenance], [false, true]);
    final warm = todayPlan(
      Plan.fromJson({
        'start_date': '2026-12-15',
        'drills': [
          {...drillJson('flow'), 'warmup': true},
          drillJson('strafe'),
        ],
      }),
      const [],
      '2026-12-15',
    );
    expect(warm.map((i) => i.drill.id), ['flow', 'strafe']);
    expect(warm.map((i) => i.focus), [false, true]);
  });

  test('play ahead: a session counts on its plan day, the next days list', () {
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
    expect(todayPlan(daily, s, '2026-12-15').single.done, isFalse);
    expect(todayPlan(daily, s, '2026-12-16').single.done, isTrue);
    final ahead = aheadPlan(daily, s, '2026-12-15');
    expect(ahead.map((d) => d.$1), [
      for (var n = 17; n <= 21; n++) '2026-12-$n',
    ]);
    expect(ahead.first.$2.single.drill.id, 'a');
    final off = Plan.fromJson({
      'start_date': '2026-12-15',
      'drills': [
        drillJson('a'),
        {...drillJson('b'), 'daily': false, 'off': 'retired'},
      ],
    });
    expect(todayPlan(off, s, '2026-12-15').map((i) => i.drill.id), ['a']);
  });

  test('weaknesses: worst first, against the earlier window', () {
    final t = CoachState.fromJson(stateJson()).matchTargets;
    final ms = [
      _m({'adr': 60}),
      _m({'adr': 100, 'moving_first_shots_pct': 30}),
      _m({'adr': 70, 'moving_first_shots_pct': 'x'}),
    ];
    final w = weaknesses(ms, t, window: 2);
    expect(w.map((x) => x.key), ['moving_first_shots_pct', 'adr']);
    expect([w.first.value, w.first.before, w.first.gap], [30, null, 1]);
    expect([w.last.value, w.last.before], [85, 60]);
    expect(w.last.target.label, 'ADR');
    expect(mean(const []), isNull);
  });

  test('the expected rating between milestones', () {
    final p = _plan();
    expect(expectedRating(p, '2026-12-01'), 9000);
    expect(expectedRating(p, '2027-01-29'), 9989);
    expect(expectedRating(p, '2030-01-01'), 15000);
    expect(
      expectedRating(Plan.fromJson({'start_date': '2026-01-01'}), '2026-02-01'),
      0,
    );
  });

  test('map names', () {
    expect(mapCode('de_mirage'), 'MIR');
    expect(mapCode('cs_o'), 'O');
    expect(mapName('de_dust2'), 'Dust2');
    expect(mapName('de_'), 'de_');
  });
}
