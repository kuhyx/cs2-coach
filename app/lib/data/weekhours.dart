/// The plan week's drill hours and how they spread over its days: the Dart
/// twin of coach/weekhours.py and coach/today.py (day_minutes, _turn), so the
/// app, the coach and the lock ask the same minutes (kuhy, 2026-12-19: "I
/// want to do a total of 6 or maybe 9 hrs of drilling this week ... the plan
/// NEEDS TO adjust to that").
library;

import 'dart:math' as math;

import 'package:cs2_coach/data/json.dart';
import 'package:cs2_coach/data/logic.dart';
import 'package:cs2_coach/data/state.dart';

/// [x] rounded half up (coach/weekhours.py half_up).
int halfUp(double x) => (x + 0.5).floor();

/// (hours, the day he set them) for [day]'s plan week, null: the plan's own
/// (coach/weekhours.py setting).
(double, String)? weekSetting(Plan plan, String day) {
  final first = weekDays(plan, day).first;
  return switch (plan.weekDrillsH[first]) {
    final Map<String, dynamic> m => (
      num0(m['h']),
      [first, str(m['from'])].reduce((a, b) => a.compareTo(b) >= 0 ? a : b),
    ),
    final num h => (h.toDouble(), first),
    _ => null,
  };
}

/// {weekday: minutes} of the weekly drills live on [day] with minutes of
/// their own (Rule DM's Sunday); a weekly drill without minutes has its
/// weekday only, so its day is no fixed one (coach/weekhours.py own_days).
Map<int, int> ownDays(Plan plan, String day) => {
  for (final d in plan.drills)
    if (!d.off &&
        !d.warmup &&
        d.liveOn(day) &&
        d.weekdayOn(day) != null &&
        d.weeklyMinutes != null)
      d.weekdayOn(day)!: d.weeklyMinutes!,
};

/// The minutes [day]'s plan week gives its weekly drills' own days.
int fixedMinutes(Plan plan, String day) => weekDays(
  plan,
  day,
).fold(0, (n, x) => n + (ownDays(plan, x)[weekday0(x)] ?? 0));

/// The drill minutes [day]'s plan week asks: his hours for it ([mine]), else
/// its drill hours plus the game hours an open gate cuts; never under its
/// weekly drills' own; null: no plan week (coach/weekhours.py drill_minutes).
int? drillMinutes(
  Plan plan,
  List<Session> sessions,
  String day, {
  bool mine = true,
}) {
  final got = mine ? weekSetting(plan, day) : null;
  final w = cycleInfo(plan, day).week;
  final int asked;
  if (got != null) {
    asked = halfUp(got.$1 * 60);
  } else if (w != null) {
    asked = halfUp(
      (w.drillsH + w.gamesH - gamesHours(plan, sessions, day)) * 60,
    );
  } else {
    return null;
  }
  return math.max(asked, fixedMinutes(plan, day));
}

/// [total] whole minutes over [weights], adding up to it exactly.
List<int> spread(List<num> weights, int total) {
  final whole = weights.fold<num>(0, (a, b) => a + b);
  if (whole <= 0) return [for (final _ in weights) 0];
  final out = <int>[];
  var run = 0.0;
  var given = 0;
  for (final w in weights) {
    run += w;
    out.add(halfUp(total * run / whole) - given);
    given += out.last;
  }
  return out;
}

/// The week's 7 days' minutes: hours set mid-week change only that day on;
/// the days before it keep their share of [base] (coach/weekhours.py shares).
List<int> shares(
  Plan plan,
  String day,
  List<num> weights,
  int total,
  int base,
) {
  final got = weekSetting(plan, day);
  final cut = got == null
      ? 0
      : dayNumber(got.$2) - dayNumber(weekDays(plan, day).first);
  if (cut <= 0) return spread(weights, total);
  final head = spread(weights, base).sublist(0, cut);
  final left = total - head.fold<int>(0, (a, b) => a + b);
  return [...head, ...spread(weights.sublist(cut), math.max(0, left))];
}

/// [day]'s minutes: the week's drill minutes over its rotation days by
/// [Plan.dayMinutes], after the weekly drills' own; no plan week: the
/// weekday's [Plan.dayMinutes]; null without them (coach/today.py
/// day_minutes).
int? dayMinutesOf(Plan plan, List<Session> sessions, String day) {
  final m = plan.dayMinutes;
  if (m.length != 7) return null;
  final total = drillMinutes(plan, sessions, day);
  if (total == null) return m[weekday0(day)];
  final days = weekDays(plan, day);
  final fixed = fixedMinutes(plan, day);
  final weights = <int>[
    for (final x in days)
      if (ownDays(plan, x).containsKey(weekday0(x))) 0 else m[weekday0(x)],
  ];
  final base = drillMinutes(plan, sessions, day, mine: false) ?? total;
  return shares(plan, day, weights, total - fixed, base - fixed)[days.indexOf(
    day,
  )];
}

/// [day]'s turn in the rotation of [turns]. A day played ahead took drill X
/// from X's own turn: that turn (the nearest, within a lap) gets the drill it
/// pushed out, so none shows twice and none drops (coach/today.py _turn;
/// kuhy, 2026-12-19: "Trade your mate TWICE on Tuesday and Wednesday").
Drill turnOn(
  Plan plan,
  List<Session> sessions,
  String day,
  List<Drill> turns,
  Set<int> fixed,
) {
  final n = turns.length;
  int at(int r) => (r + (n % (7 - fixed.length) == 0 ? r ~/ n : 0)) % n;
  final ids = [for (final t in turns) t.id];
  final swaps = <int, int>{};
  for (final s in sessions) {
    final p = s.forDay;
    if (p.isEmpty || fixed.contains(weekday0(p)) || p == day) continue;
    final x = ids.indexOf(s.drill);
    if (x < 0) continue;
    final rp = rotationIndex(plan.startDate, p, fixed);
    final near = [
      for (var q = math.max(0, rp - n + 1); q < rp + n; q++)
        if (at(q) == x && q != rp) q,
    ];
    if (at(rp) == x || near.isEmpty) continue;
    int far(int q) => (q - rp).abs() * 2 - (q > rp ? 1 : 0);
    swaps[near.reduce((a, b) => far(a) <= far(b) ? a : b)] = at(rp);
  }
  return turns[swaps[rotationIndex(plan.startDate, day, fixed)] ??
      at(rotationIndex(plan.startDate, day, fixed))];
}
