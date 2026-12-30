/// The plan week's days filled with what was played (coach/today.py _fill),
/// split from logic.dart (the size cap).
library;

import 'dart:math' as math;

import 'package:cs2_coach/data/logic.dart';
import 'package:cs2_coach/data/state.dart';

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
    final (d, m, _) = out[x] ?? (null, 0, null);
    if (d == null) continue;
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
