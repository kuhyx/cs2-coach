/// Progress: the Premier rating against the plan's line, each drill's
/// results against its gate, and the match metrics short of their targets.
library;

import 'dart:math' as math;

import 'package:cs2_coach/data/logic.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/screens/history.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/ui/common.dart';
import 'package:design_system/design_system.dart';
import 'package:fl_chart/fl_chart.dart';
import 'package:material_ui/material_ui.dart';

/// The progress tab.
class ProgressScreen extends StatelessWidget {
  /// The progress in [store]'s state.
  const new(this.store, {super.key});

  /// The coach.
  final CoachStore store;

  @override
  Widget build(BuildContext context) {
    final st = store.state!;
    final scheme = Theme.of(context).colorScheme;
    final weak = weaknesses(st.matches, st.matchTargets);
    return ListView(
      padding: const EdgeInsets.all(AppSpacing.sm),
      children: [
        Section(
          'Premier rating',
          trailing: const Text('you · plan'),
          children: [
            SizedBox(height: 200, child: _ratingChart(st, scheme)),
            LogList(store, 'rating', [
              for (final r in st.ratings) (r.index, r.date, fmt(r.rating, 0)),
            ]),
          ],
        ),
        PracticeSection(st),
        Section(
          'Match metrics (last 10 matches)',
          children: [
            if (weak.isEmpty) const Text('No matches yet.'),
            for (final w in weak) _weakness(w),
          ],
        ),
        for (final d in st.plan.drills)
          if (st.sessions.any((s) => s.drill == d.id))
            Section(
              d.name,
              trailing: Text('gate ${d.higher ? '≥' : '≤'} ${fmt(d.target)}'),
              children: [
                SizedBox(height: 120, child: _drillChart(d, st, scheme)),
                LogList(store, 'session', [
                  for (final s in st.sessions)
                    if (s.drill == d.id)
                      (
                        s.index,
                        s.date,
                        '${fmt(s.value)}${s.verified ? ' ✓ verified' : ''}',
                      ),
                ]),
              ],
            ),
      ],
    );
  }

  static Widget _ratingChart(CoachState st, ColorScheme scheme) {
    final start = dayNumber(st.plan.startDate);
    double x(String iso) => (dayNumber(iso) - start).toDouble();
    final mine = [for (final r in st.ratings) FlSpot(x(r.date), r.rating)];
    final end = [28.0, x(st.today), for (final s in mine) s.x].reduce(math.max);
    final plan = [
      for (var d = 0.0; d < end + 7; d += 7)
        FlSpot(d, expectedRating(st.plan, isoFromDay(start + d.round()))),
    ];
    return LineChart(
      LineChartData(
        minX: 0,
        maxX: end + 7,
        gridData: const FlGridData(drawVerticalLine: false),
        borderData: FlBorderData(show: false),
        titlesData: const FlTitlesData(
          topTitles: AxisTitles(),
          rightTitles: AxisTitles(),
          leftTitles: AxisTitles(
            sideTitles: SideTitles(showTitles: true, reservedSize: 48),
          ),
          bottomTitles: AxisTitles(
            axisNameWidget: Text('days since the start'),
            sideTitles: SideTitles(
              showTitles: true,
              reservedSize: 24,
              interval: 7,
            ),
          ),
        ),
        lineBarsData: [
          LineChartBarData(
            spots: plan,
            color: scheme.onSurfaceVariant,
            dashArray: const [6, 4],
            dotData: const FlDotData(show: false),
          ),
          LineChartBarData(spots: mine, color: scheme.primary, barWidth: 3),
        ],
      ),
    );
  }

  static Widget _drillChart(Drill d, CoachState st, ColorScheme scheme) {
    final mine = [
      for (final (i, s) in st.sessions.where((s) => s.drill == d.id).indexed)
        FlSpot(i.toDouble(), s.value),
    ];
    return LineChart(
      LineChartData(
        gridData: const FlGridData(drawVerticalLine: false),
        borderData: FlBorderData(show: false),
        titlesData: const FlTitlesData(
          topTitles: AxisTitles(),
          rightTitles: AxisTitles(),
          bottomTitles: AxisTitles(),
          leftTitles: AxisTitles(
            sideTitles: SideTitles(showTitles: true, reservedSize: 40),
          ),
        ),
        extraLinesData: ExtraLinesData(
          horizontalLines: [
            HorizontalLine(
              y: d.target,
              color: AppPalette.success,
              dashArray: const [6, 4],
            ),
          ],
        ),
        lineBarsData: [
          LineChartBarData(
            spots: mine,
            color: scheme.primary,
            barWidth: 2,
            dotData: FlDotData(
              getDotPainter: (spot, _, _, _) => FlDotCirclePainter(
                radius: 3,
                color: d.passes(spot.y)
                    ? AppPalette.success
                    : AppPalette.danger,
              ),
            ),
          ),
        ],
      ),
    );
  }

  static Widget _weakness(Weakness w) {
    final t = w.target;
    final share = t.higher
        ? (t.target == 0 ? 1.0 : w.value / t.target)
        : (w.value == 0 ? 1.0 : t.target / w.value);
    final ok = w.gap <= 0;
    final before = w.before;
    final better =
        before != null && w.value != before && (w.value > before) == t.higher;
    final trend = before == null
        ? ''
        : ' · before ${fmt(before)}${better ? ' ▲' : ''}';
    return Padding(
      padding: const EdgeInsets.only(bottom: AppSpacing.sm),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            '${t.label}: ${fmt(w.value)} '
            '(${t.higher ? '≥' : '≤'} ${fmt(t.target)})$trend',
          ),
          LinearProgressIndicator(
            value: share.clamp(0, 1).toDouble(),
            color: ok ? AppPalette.success : AppPalette.danger,
          ),
        ],
      ),
    );
  }
}
