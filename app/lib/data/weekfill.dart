/// The plan week's days filled with what was played (coach/today.py _fill),
/// split from logic.dart (the size cap).
library;

import 'dart:math' as math;

import 'package:cs2_coach/data/logic.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/data/weekhours.dart';

/// The plan week's days as {day: (drill, day's minutes, gates, minutes
/// paid)} (coach/today.py fillWeek). Only the drill's own minutes in the plan
/// week count for it (its first part's and a merged drill's too), its earlier
/// days first. What a drill played over its days' minutes fills what the days
/// AFTER its last one still miss, the earliest first (kuhy, 2026-12-21: 130′ of
/// Spray on its Friday: "the extra 40 minutes ... should be moved to
/// Saturday").
Map<String, (Drill, int, Map<String, bool>, int)> fillWeek(
  Plan plan,
  List<Session> sessions,
  String day,
  Map<String, Map<String, int>> played,
) {
  final week = weekDays(plan, day);
  final out = <String, (Drill, int, Map<String, bool>)>{};
  for (final x in week) {
    if (pickDrill(plan, sessions, x) case final got?) out[x] = got;
  }
  final paid = {for (final x in out.keys) x: 0};
  final left = <String, int>{};
  for (final x in week) {
    final (d, m, gates) = out[x] ?? (null, 0, null);
    if (d == null || gates == null) continue;
    final ids = {
      d.id,
      d.leadIn,
      for (final y in plan.drills)
        if (y.mergedInto == d.id) y.id,
    };
    left[d.id] ??= week.fold(
      0,
      (n, w) =>
          n +
          (played[w]?.entries ?? const <MapEntry<String, int>>[])
              .where((e) => ids.contains(e.key))
              .fold(0, (a, e) => a + e.value),
    );
    final take = math.min(left[d.id]!, m);
    paid[x] = take;
    out[x] = (d, excuse(plan, x, m, take), gates);
    left[d.id] = left[d.id]! - take;
  }
  final lasts = {
    for (final id in left.keys) id: week.lastWhere((x) => out[x]?.$1.id == id),
  };
  for (final id
      in (left.keys.toList()..sort((a, b) => lasts[a]!.compareTo(lasts[b]!)))) {
    for (final x in week) {
      if (x.compareTo(lasts[id]!) > 0 && out.containsKey(x) && left[id]! > 0) {
        final give = math.min(left[id]!, out[x]!.$2 - paid[x]!);
        paid[x] = paid[x]! + give;
        left[id] = left[id]! - give;
      }
    }
  }
  return {
    for (final e in out.entries)
      e.key: (e.value.$1, e.value.$2, e.value.$3, paid[e.key]!),
  };
}

/// [rest] minutes over a week's open [days], (day, the minutes it needs,
/// whether they are its weekly drill's own): those in full, then the others,
/// the earlier first, none over its need. [exact] ([rest] is the lock's own
/// count): what is over goes on the last day that needs any, so the days add
/// up to [rest] (coach/weekhours.py deal; kuhy, 2026-12-30: "thats 323
/// minutes ... but 8.6 - 1.9 is 6.7 (!!!)").
Map<String, int> deal(
  List<(String, int, bool)> days,
  int rest, {
  required bool exact,
}) {
  final out = {
    for (final (x, need, own) in days)
      if (own) x: need,
  };
  var over = rest - out.values.fold<int>(0, (a, b) => a + b);
  String? last;
  for (final (x, need, own) in days) {
    if (own) continue;
    final give = math.max(0, math.min(need, over));
    out[x] = give;
    over -= give;
    if (need > 0) last = x;
  }
  if (exact && last != null && over > 0) out[last] = out[last]! + over;
  return out;
}

/// [day]'s [minutes] once some are [played]: less what the week did not ask of
/// it when he started it ([Plan.excused]), never under what he played, so a
/// day he did in full does not open again (coach/weekhours.py excuse; kuhy,
/// 2026-12-30: Counter-strafe asked 16′, he played 16, and an hour later it
/// asked 23 more).
int excuse(Plan plan, String day, int minutes, int played) => played == 0
    ? minutes
    : math.max(played, minutes - (plan.excused[day] ?? 0));

/// [over] (what the lock wants above all the open days need) as the drills
/// not done on the days [behind], (day, minutes undone): past, or paid by the
/// bank; the first of them first (coach/weekhours.py missed; kuhy, 2026-12-30:
/// Sunday asked 77′ of Rule DM with 23 left of it, "why? ... I ALREADY did
/// 101 minutes": 54 were Tuesday's and Wednesday's drills).
Map<String, int> missed(List<(String, int)> behind, int over) {
  final out = <String, int>{};
  var rest = over;
  for (final (x, undone) in behind) {
    final give = math.max(0, math.min(undone, rest));
    out[x] = give;
    rest -= give;
  }
  return out;
}

/// What the days of [day]'s plan week ask from [from] (today) on, and what
/// was missed on the others, the drills he has begun first, then the rest, each
/// the earliest first: together the lock's own count ([left]) when it has one
/// (coach/weekhours.py week_asks). [filled] is [fillWeek]'s. Null: a
/// week without drill hours.
({Map<String, int> asks, Map<String, int> gone})? weekAsks(
  Plan plan,
  List<Session> sessions,
  Map<String, (Drill, int, Map<String, bool>, int)> filled,
  String day,
  String from, {
  required Map<String, int> owed,
  required Map<String, Map<String, int>> played,
  required Map<String, int> left,
}) {
  final target = weekTarget(plan, sessions, day);
  if (target == null) return null;
  final monday = weekDays(plan, day).first;
  final lock = left[from.compareTo(monday) > 0 ? from : monday];
  bool open(String x) =>
      x.compareTo(from) >= 0 && (lock == null || owed[x] != 0);
  final days = [
    for (final MapEntry(key: x, value: (_, m, _, p)) in filled.entries)
      if (open(x)) (x, m - p, ownDays(plan, x).containsKey(weekday0(x))),
  ];
  final rest = lock ?? target - weekPlayed(plan, day, played);
  final behind = [
    for (final MapEntry(key: x, value: (_, m, _, p)) in filled.entries)
      if (lock != null && !open(x)) (x, m - p, p > 0),
  ];
  final given = missed([
    for (final begun in [true, false])
      for (final (x, undone, b) in behind)
        if (b == begun) (x, undone),
  ], rest - days.fold(0, (n, d) => n + d.$2));
  final gone = {for (final (x, _, _) in behind) x: given[x]!}; // by day again
  final asks = deal(
    days,
    rest - gone.values.fold(0, (a, b) => a + b),
    exact: lock != null,
  );
  return (asks: asks, gone: gone);
}

/// The drills missed in the plan weeks [today] and the days ahead of it lie
/// in: day -> (its drill, the minutes the lock still wants for it).
Map<String, (Drill, int)> missedPlan(
  Plan plan,
  List<Session> sessions,
  String today, {
  required Map<String, int> owed,
  required Map<String, Map<String, int>> played,
  required Map<String, int> left,
}) {
  final out = <String, (Drill, int)>{};
  for (final day in [today, isoFromDay(dayNumber(today) + aheadDays)]) {
    final filled = fillWeek(plan, sessions, day, played);
    final week = weekAsks(
      plan,
      sessions,
      filled,
      day,
      today,
      owed: owed,
      played: played,
      left: left,
    );
    for (final MapEntry(key: x, value: m) in (week?.gone ?? const {}).entries) {
      if (m > 0) out[x] = (filled[x]!.$1, m);
    }
  }
  return out;
}
