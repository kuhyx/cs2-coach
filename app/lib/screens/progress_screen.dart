/// Progress: the Premier rating against the plan's line, each drill's
/// results against its gate, and the match metrics short of their targets.
library;

import 'dart:math' as math;

import 'package:cs2_coach/data/logic.dart';
import 'package:cs2_coach/data/metrics.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/screens/history.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/ui/chart.dart';
import 'package:cs2_coach/ui/common.dart';
import 'package:cs2_coach/ui/fit.dart';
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
    final drills = [
      for (final d in st.plan.drills)
        if (st.sessions.any((s) => s.drill == d.id)) d,
    ];
    Widget fill(Widget w) => Padding(
      padding: const EdgeInsets.symmetric(vertical: AppSpacing.xs),
      child: w,
    );
    return DefaultTabController(
      length: 4,
      child: Column(
        children: [
          const TabBar(
            tabs: [
              Tab(text: 'Rating'),
              Tab(text: 'Practice'),
              Tab(text: 'Matches'),
              Tab(text: 'Drills'),
            ],
          ),
          Expanded(
            child: TabBarView(
              physics: const NeverScrollableScrollPhysics(),
              children: [
                fill(
                  Section(
                    'Premier',
                    fill: true,
                    children: [
                      Expanded(child: _ratingChart(st, scheme)),
                      LogList(store, 'rating', [
                        for (final r in st.ratings)
                          (r.index, r.date, fmt(r.rating, 0)),
                      ]),
                    ],
                  ),
                ),
                fill(PracticeSection(st)),
                fill(
                  Section(
                    'Matches · 10',
                    fill: true,
                    children: [
                      if (weak.isEmpty) const Empty(Icons.scoreboard, 'Empty'),
                      Expanded(
                        child: FitList(
                          count: weak.length,
                          extent: 48,
                          item: (context, i) => AppCard(
                            padding: const EdgeInsets.fromLTRB(
                              AppSpacing.sm,
                              AppSpacing.xs,
                              AppSpacing.sm,
                              0,
                            ),
                            onTap: () => _metricSheet(context, weak[i], st),
                            child: _weakness(weak[i]),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
                fill(
                  drills.isEmpty
                      ? const Center(
                          child: Empty(Icons.fitness_center, 'Empty'),
                        )
                      : FitList(
                          count: drills.length,
                          extent: 250,
                          item: (_, i) =>
                              _drill(drills[i], st, Theme.of(context)),
                        ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _drill(Drill d, CoachState st, ThemeData theme) => Section(
    d.name,
    fill: true,
    trailing: Text('gate ${d.higher ? '≥' : '≤'} ${fmt(d.target)}'),
    children: [
      Expanded(child: _drillChart(d, st, theme)),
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
  );

  static Widget _ratingChart(CoachState st, ColorScheme scheme) {
    final start = dayNumber(st.plan.startDate);
    double x(String iso) => (dayNumber(iso) - start).toDouble();
    final mine = [for (final r in st.ratings) FlSpot(x(r.date), r.rating)];
    final end = [28.0, x(st.today), for (final s in mine) s.x].reduce(math.max);
    final plan = [
      for (var d = 0.0; d < end + 7; d += 7)
        FlSpot(d, expectedRating(st.plan, isoFromDay(start + d.round()))),
    ];
    return Chart(
      lines: [
        ChartLine(
          name: 'plan',
          points: plan,
          color: scheme.onSurfaceVariant,
          dashed: true,
        ),
        ChartLine(name: 'you', points: mine, color: scheme.primary),
      ],
      yTitle: 'Premier',
      xTitle: 'Weeks',
      xLabel: (d) => monthDay(isoFromDay(start + d.round())),
      xInterval: 7,
      minX: 0,
      maxX: end + 7,
    );
  }

  static Widget _drillChart(Drill d, CoachState st, ThemeData theme) {
    final mine = st.sessions.where((s) => s.drill == d.id).toList();
    final (label, every) = inOrder([for (final s in mine) s.date]);
    final status =
        theme.extension<AppStatusColors>() ?? const AppStatusColors.standard();
    return Chart(
      lines: [
        ChartLine(
          name: 'you',
          points: [
            for (final (i, s) in mine.indexed) FlSpot(i.toDouble(), s.value),
          ],
          color: theme.colorScheme.primary,
          dot: (y) => d.passes(y) ? status.success : status.danger,
        ),
      ],
      target: d.target,
      higher: d.higher,
      targetName: 'gate ${d.higher ? '≥' : '≤'} ${fmt(d.target)}',
      yTitle: d.metric.replaceAll('_', ' ').replaceAll('pct', '%'),
      xTitle: 'Session',
      xLabel: label,
      xInterval: every,
    );
  }

  /// [w]'s every match in order against its target.
  static Future<void> _metricSheet(
    BuildContext context,
    Weakness w,
    CoachState st,
  ) {
    final t = w.target;
    final played = [
      for (final m in st.matches)
        if (m.metric(w.key) case final v?) (m.date, v),
    ];
    final (label, every) = inOrder([for (final (d, _) in played) d]);
    return showSheet(context, t.label, [
      SizedBox(
        height: 300,
        child: Chart(
          lines: [
            ChartLine(
              name: 'you',
              points: [
                for (final (i, (_, v)) in played.indexed)
                  FlSpot(i.toDouble(), v),
              ],
              color: Theme.of(context).colorScheme.primary,
            ),
          ],
          target: t.target,
          higher: t.higher,
          targetName: 'target ${t.higher ? '≥' : '≤'} ${fmt(t.target)}',
          minY: 0,
          yTitle: t.label,
          xTitle: 'Matches →',
          xLabel: label,
          xInterval: every,
        ),
      ),
    ]);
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
      padding: const EdgeInsets.only(bottom: AppSpacing.xs),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            spacing: AppSpacing.sm,
            children: [
              AppDot(tone: ok ? AppPillTone.success : AppPillTone.danger),
              Expanded(
                child: Text(
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  '${t.label}: ${fmt(w.value)} '
                  '(${t.higher ? '≥' : '≤'} ${fmt(t.target)})$trend',
                ),
              ),
            ],
          ),
          LinearProgressIndicator(value: share.clamp(0, 1).toDouble()),
        ],
      ),
    );
  }
}
