/// What the progress and match screens compute over the matches and the plan's
/// milestones: the mean of a metric, the weakest metrics against their targets,
/// the rating the plan expects and a map's short names (split from
/// logic.dart).
library;

import 'dart:math' as math;

import 'package:cs2_coach/data/logic.dart';
import 'package:cs2_coach/data/state.dart';

/// The mean of [xs], null when empty.
double? mean(Iterable<double> xs) =>
    xs.isEmpty ? null : xs.reduce((a, b) => a + b) / xs.length;

/// A match metric against its target.
class Weakness {
  /// See the fields.
  const new(this.key, this.target, this.value, this.before);

  /// The metric.
  final String key;

  /// Its target.
  final Target target;

  /// The mean of the recent matches.
  final double value;

  /// The mean of the matches before them, null when none.
  final double? before;

  /// Relative distance to the target; above 0 is short.
  double get gap => target.gap(value);
}

/// Every targeted metric over the last [window] matches, worst first.
List<Weakness> weaknesses(
  List<MatchSummary> matches,
  Map<String, Target> targets, {
  int window = 10,
}) {
  final n = matches.length;
  final recent = matches.sublist(math.max(0, n - window));
  final prev = matches.sublist(math.max(0, n - 2 * window), n - recent.length);
  Iterable<double> values(List<MatchSummary> ms, String key) => [
    for (final m in ms) ?m.metric(key),
  ];
  final out = <Weakness>[
    for (final MapEntry(:key, :value) in targets.entries)
      if (mean(values(recent, key)) case final v?)
        Weakness(key, value, v, mean(values(prev, key))),
  ]..sort((a, b) => b.gap.compareTo(a.gap));
  return out;
}

/// The rating the plan expects on [iso] (linear between milestones).
double expectedRating(Plan plan, String iso) {
  final start = dayNumber(plan.startDate);
  final pts = [
    for (final (m, r) in plan.milestones)
      ((start + m * monthDays).roundToDouble(), r),
  ];
  if (pts.isEmpty) return 0;
  final x = dayNumber(iso).toDouble();
  if (x <= pts.first.$1) return pts.first.$2;
  for (var i = 1; i < pts.length; i++) {
    if (x <= pts[i].$1) {
      final (ax, ay) = pts[i - 1];
      final (bx, by) = pts[i];
      return (ay + (by - ay) * (x - ax) / (bx - ax)).roundToDouble();
    }
  }
  return pts.last.$2;
}

/// de_mirage -> MIR.
String mapCode(String map) {
  final short = map.replaceFirst(RegExp('^(de|cs|ar)_'), '');
  return short.substring(0, math.min(3, short.length)).toUpperCase();
}

/// de_mirage -> Mirage.
String mapName(String map) {
  final short = map.replaceFirst(RegExp('^(de|cs|ar)_'), '');
  return short.isEmpty ? map : short[0].toUpperCase() + short.substring(1);
}
