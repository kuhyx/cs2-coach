/// The plan: the year's phases and milestones, the 3-week cycle, every
/// drill with its gate and streak, and the start date.
library;

import 'package:cs2_coach/data/logic.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/ui/common.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// The plan tab.
class PlanScreen extends StatelessWidget {
  /// The plan of [store]'s state.
  const new(this.store, {super.key});

  /// The coach.
  final CoachStore store;

  @override
  Widget build(BuildContext context) {
    final st = store.state!;
    final plan = st.plan;
    final c = cycleInfo(plan, st.today);
    final current = TextStyle(
      color: Theme.of(context).colorScheme.primary,
      fontWeight: FontWeight.bold,
    );
    return ListView(
      padding: const EdgeInsets.all(AppSpacing.sm),
      children: [
        Section(
          'Year plan',
          trailing: TextButton.icon(
            key: const ValueKey('start-date'),
            onPressed: () => _pickStart(context, plan),
            icon: const Icon(Icons.event),
            label: Text('From ${plan.startDate}'),
          ),
          children: [
            for (final p in plan.phases)
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: Text('M ${p.months}'),
                title: Text(
                  '${p.name} · ${p.target}',
                  style: identical(p, c.phase) ? current : null,
                ),
                subtitle: Text(p.goal),
              ),
            if (plan.milestones.isNotEmpty)
              Text(
                'Milestones: ${[for (final (m, r) in plan.milestones) //
                'month ${fmt(m)}: ${fmt(r, 0)}'].join(' · ')}',
              ),
          ],
        ),
        Section(
          'The 3-week cycle',
          trailing: Text('Cycle ${c.cycle}'),
          children: [
            for (final (i, w) in plan.cycleWeeks.indexed)
              ListTile(
                contentPadding: EdgeInsets.zero,
                dense: true,
                leading: Text('${i + 1}'),
                title: Text(
                  w.name,
                  style: c.started && i == c.cycleWeek ? current : null,
                ),
                subtitle: Text(
                  'Drills ${fmt(w.drillsH)} h · games ${fmt(w.gamesH)} h · '
                  'review ${fmt(w.reviewH)} h',
                ),
              ),
          ],
        ),
        Section(
          'Drills',
          trailing: Text('Gate: ${plan.passStreak} in a row'),
          children: [for (final d in plan.drills) _drill(d, st)],
        ),
      ],
    );
  }

  Widget _drill(Drill d, CoachState st) {
    final g = gateStatus(d, st.sessions, st.plan.passStreak);
    return ListTile(
      contentPadding: EdgeInsets.zero,
      leading: Icon(
        g.passed ? Icons.verified : Icons.lock_open,
        color: g.passed ? AppPalette.success : null,
      ),
      title: Text(
        '${d.name} · ${d.minutes}′${d.daily ? ' daily' : ' rotating'}',
      ),
      subtitle: Text(
        [
          d.gate,
          if (g.passedOn case final on?) 'passed $on',
          'streak ${g.streak}/${st.plan.passStreak}',
          if (g.last != null) 'last ${fmt(g.last)} · best ${fmt(g.best)}',
          d.how,
        ].join('\n'),
      ),
      isThreeLine: true,
    );
  }

  Future<void> _pickStart(BuildContext context, Plan plan) async {
    final now = DateTime.parse(plan.startDate);
    final day = await showDatePicker(
      context: context,
      initialDate: now,
      firstDate: DateTime(2024),
      lastDate: DateTime(2035),
      helpText: 'The plan starts on',
    );
    if (day == null || !context.mounted) return;
    final iso = day.toIso8601String().substring(0, 10);
    await runAction(
      context,
      () => store.act('settings', {'start_date': iso}),
      done: 'The plan starts on $iso',
    );
  }
}
