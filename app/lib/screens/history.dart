/// The logs behind the progress charts: practice (what the keys did at each
/// first shot), every drill session and every rating, deletable.
library;

import 'package:cs2_coach/data/metrics.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/ui/chart.dart';
import 'package:cs2_coach/ui/common.dart';
import 'package:cs2_coach/ui/fit.dart';
import 'package:design_system/design_system.dart';
import 'package:fl_chart/fl_chart.dart';
import 'package:material_ui/material_ui.dart';

/// The practice logs: the last 5 against their targets, and a chart.
class PracticeSection extends StatelessWidget {
  /// The practice of [st].
  const new(this.st, {super.key});

  /// The coach's state.
  final CoachState st;

  static const _moving = 'moving_pct';
  static const _counter = 'counter_of_moving_stops_pct';

  @override
  Widget build(BuildContext context) {
    final logs = st.inputs;
    final last = logs.sublist(logs.length < 5 ? 0 : logs.length - 5);
    double? avg(String k) => mean([for (final l in last) ?l.metric(k)]);
    Widget stat(String key, String label) {
      final v = avg(key);
      final t = st.inputTargets[key];
      final ok = v != null && t != null && t.gap(v) <= 0;
      final judged = t != null && v != null;
      return Row(
        mainAxisSize: MainAxisSize.min,
        spacing: AppSpacing.xs,
        children: [
          if (judged)
            Icon(
              ok ? Icons.check_circle : Icons.cancel,
              size: 16,
              color: ok
                  ? context.statusColors.success
                  : context.statusColors.danger,
            ),
          Flexible(child: Text('$label ${fmt(v)} %')),
        ],
      );
    }

    return Section(
      'Practice · 5',
      fill: true,
      children: [
        if (logs.isEmpty)
          const Empty(Icons.keyboard, 'Empty')
        else ...[
          Wrap(
            spacing: AppSpacing.md,
            runSpacing: AppSpacing.xs,
            children: [
              stat(_moving, 'Moving'),
              stat(_counter, 'Counter-strafed'),
              Text('Delay ${fmt(avg('median_stop_to_shot_ms'), 0)} ms'),
              Text('Shots ${logs.fold(0, (n, l) => n + l.firstShots)}'),
            ],
          ),
          Expanded(child: _chart(context)),
        ],
      ],
    );
  }

  Widget _chart(BuildContext context) {
    final (label, every) = inOrder([for (final l in st.inputs) l.date]);
    ChartLine line(String key, String name, Color color) => ChartLine(
      name: name,
      points: [
        for (final (i, l) in st.inputs.indexed)
          if (l.metric(key) case final v?) FlSpot(i.toDouble(), v),
      ],
      color: color,
    );
    final moving = st.inputTargets[_moving];
    return Chart(
      lines: [
        line(_moving, 'moving', context.statusColors.danger),
        line(_counter, 'counter-strafed', Colors.lightBlue),
      ],
      target: moving?.target,
      targetName: moving == null ? null : 'moving ≤ ${fmt(moving.target)} %',
      minY: 0,
      maxY: 100,
      yTitle: 'Shots %',
      xTitle: 'Log',
      xLabel: label,
      xInterval: every,
    );
  }
}

/// [rows] behind a "N logged" fold, newest first, each deletable.
class LogList extends StatelessWidget {
  /// The [kind] (session or rating) entries of [store]: (index, date, text).
  const new(this.store, this.kind, this.rows, {super.key});

  /// The coach.
  final CoachStore store;

  /// session or rating.
  final String kind;

  /// (index in the coach's file, day, what).
  final List<(int, String, String)> rows;

  @override
  Widget build(BuildContext context) => TextButton(
    onPressed: rows.isEmpty
        ? null
        : () => showSheet(context, '${rows.length} logged', [
            SizedBox(
              height: 340,
              child: FitList(
                count: rows.length,
                extent: 48,
                item: (sheet, i) {
                  final (index, date, text) = rows[rows.length - 1 - i];
                  return ListTile(
                    contentPadding: EdgeInsets.zero,
                    leading: Text(date),
                    title: Text(text),
                    trailing: index < 0
                        ? null
                        : IconButton(
                            tooltip: 'Delete',
                            icon: const Icon(Icons.delete_outline),
                            onPressed: () =>
                                _delete(context, sheet, index, date, text),
                          ),
                  );
                },
              ),
            ),
          ]),
    child: Text('${rows.length} logged'),
  );

  /// Deletes entry [index] once confirmed, closing the [sheet] it was in.
  Future<void> _delete(
    BuildContext context,
    BuildContext sheet,
    int index,
    String date,
    String text,
  ) async {
    final yes = await confirmDestructive(
      context,
      title: 'Delete?',
      message: '$date: $text',
    );
    if (!yes || !context.mounted) return;
    if (sheet.mounted) Navigator.of(sheet).pop();
    await runAction(
      context,
      () => store.act('delete', {'kind': kind, 'index': index}),
      done: 'Deleted',
    );
  }
}
