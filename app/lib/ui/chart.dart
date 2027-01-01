/// Charts drawn alike on every screen (kuhy, 2026-12-17: "why are Y and X
/// axis not labeled? I have no idea what I am looking at"): both axes titled,
/// a key naming every line, the target dashed with its passing side shaded,
/// and results in order (1..N, each dated) rather than on a calendar, where
/// three matches of one day stood in one vertical line.
library;

import 'dart:math' as math;

import 'package:design_system/design_system.dart';
import 'package:fl_chart/fl_chart.dart';
import 'package:material_ui/material_ui.dart';

/// One line of a [Chart].
class ChartLine {
  /// [points] named [name] in [color]; [dashed] for a plan; [dot] colours
  /// each point by its value (pass or fail against a gate).
  const new({
    required this.name,
    required this.points,
    required this.color,
    this.dashed = false,
    this.dot,
  });

  /// Its name in the key.
  final String name;

  /// Its points.
  final List<FlSpot> points;

  /// Its colour.
  final Color color;

  /// Dashed (a plan), no dots.
  final bool dashed;

  /// Each point's dot colour by its value.
  final Color Function(double y)? dot;
}

/// MM.DD of an ISO day, as the match list shows it.
String monthDay(String iso) => '${iso.substring(5, 7)}.${iso.substring(8, 10)}';

/// The x label of point x of results dated [dates], in order: its number
/// and its date, at most about [fit] of them across.
(String Function(double), double) inOrder(List<String> dates, {int fit = 6}) {
  final every = (dates.length / fit).ceil().clamp(1, 1 << 20).toDouble();
  return (
    (x) {
      final i = x.round();
      if (i < 0 || i >= dates.length) return '';
      return '${i + 1}\n${monthDay(dates[i])}';
    },
    every,
  );
}

/// A line chart with its axes titled, its lines keyed and its target shown.
class Chart extends StatelessWidget {
  /// [lines] against [target] (passing above it when [higher], below when
  /// not, unshaded when null), y measured as [yTitle], x running as
  /// [xTitle] labelled by [xLabel] every [xInterval].
  const new({
    required this.lines,
    required this.yTitle,
    required this.xTitle,
    required this.xLabel,
    this.xInterval = 1,
    this.target,
    this.higher,
    this.targetName,
    this.minX,
    this.maxX,
    this.minY,
    this.maxY,
    super.key,
  });

  /// The lines.
  final List<ChartLine> lines;

  /// What y measures, in what.
  final String yTitle;

  /// What runs along x.
  final String xTitle;

  /// The label of an x tick.
  final String Function(double x) xLabel;

  /// Every how many x a label.
  final double xInterval;

  /// The target line.
  final double? target;

  /// Which side of [target] passes.
  final bool? higher;

  /// The target in the key ("target ≤ 15 %").
  final String? targetName;

  /// The x range's start (default: the first point, half a step before).
  final double? minX;

  /// The x range's end (default: the last point, half a step after).
  final double? maxX;

  /// The y range's bottom (default: the points and the target).
  final double? minY;

  /// The y range's top (default: the points and the target).
  final double? maxY;

  static const _small = TextStyle(fontSize: 10);

  @override
  Widget build(BuildContext context) {
    final muted = Theme.of(context).colorScheme.onSurfaceVariant;
    final t = target;
    final xs = [for (final l in lines) ...l.points.map((p) => p.x)];
    double lo(List<double> v, double none) =>
        v.isEmpty ? none : v.reduce(math.min);
    double hi(List<double> v, double none) =>
        v.isEmpty ? none : v.reduce(math.max);
    final x0 = minX ?? lo(xs, 0) - .5;
    final x1 = maxX ?? hi(xs, 0) + .5;
    final ys = [for (final l in lines) ...l.points.map((p) => p.y), ?t];
    final top = maxY ?? hi(ys, 1);
    final bottom = minY ?? lo(ys, 0);
    final pad = top == bottom ? 1 : (top - bottom) * .1;
    final y0 = minY ?? bottom - pad;
    final y1 = maxY ?? top + pad;
    final zone = context.statusColors.success.withValues(alpha: .14);
    Widget key(Widget swatch, String name) => Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        swatch,
        const SizedBox(width: 4),
        Flexible(child: Text(name, style: _small.copyWith(color: muted))),
      ],
    );
    Widget bar(Color c, [double h = 3]) =>
        Container(width: 14, height: h, color: c);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Wrap(
          spacing: AppSpacing.sm,
          children: [
            for (final l in lines) key(bar(l.color), l.name),
            if (t != null && targetName != null)
              key(bar(context.statusColors.success), targetName!),
            if (t != null && higher != null) key(bar(zone, 10), '✓'),
          ],
        ),
        const SizedBox(height: AppSpacing.xs),
        Expanded(
          child: LineChart(
            LineChartData(
              minX: x0,
              maxX: x1,
              minY: y0,
              maxY: y1,
              gridData: const FlGridData(drawVerticalLine: false),
              borderData: FlBorderData(show: false),
              titlesData: FlTitlesData(
                topTitles: const AxisTitles(),
                rightTitles: const AxisTitles(),
                leftTitles: AxisTitles(
                  axisNameSize: 16,
                  axisNameWidget: Text(yTitle, style: _small),
                  sideTitles: SideTitles(
                    showTitles: true,
                    reservedSize: 40,
                    minIncluded: false,
                    maxIncluded: false,
                    getTitlesWidget: (v, meta) => SideTitleWidget(
                      meta: meta,
                      child: Text(meta.formattedValue, style: _small),
                    ),
                  ),
                ),
                bottomTitles: AxisTitles(
                  axisNameSize: 16,
                  axisNameWidget: Text(xTitle, style: _small),
                  sideTitles: SideTitles(
                    showTitles: true,
                    reservedSize: 28,
                    interval: xInterval,
                    getTitlesWidget: (v, meta) => SideTitleWidget(
                      meta: meta,
                      space: 2,
                      child: Text(
                        xLabel(v),
                        textAlign: TextAlign.center,
                        style: _small,
                      ),
                    ),
                  ),
                ),
              ),
              rangeAnnotations: RangeAnnotations(
                horizontalRangeAnnotations: [
                  if (t != null && higher != null)
                    HorizontalRangeAnnotation(
                      y1: higher! ? t : y0,
                      y2: higher! ? y1 : t,
                      color: zone,
                    ),
                ],
              ),
              extraLinesData: ExtraLinesData(
                horizontalLines: [
                  if (t != null)
                    HorizontalLine(
                      y: t,
                      color: context.statusColors.success,
                      dashArray: const [6, 4],
                    ),
                ],
              ),
              lineBarsData: [
                for (final l in lines)
                  LineChartBarData(
                    spots: l.points,
                    color: l.color,
                    barWidth: l.dashed ? 1.5 : 2.5,
                    dashArray: l.dashed ? const [6, 4] : null,
                    dotData: FlDotData(
                      show: !l.dashed,
                      getDotPainter: (spot, _, _, _) => FlDotCirclePainter(
                        radius: 3,
                        color: l.dot?.call(spot.y) ?? l.color,
                        strokeWidth: 0,
                      ),
                    ),
                  ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}
