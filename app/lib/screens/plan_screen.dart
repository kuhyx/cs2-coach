/// The plan: the year's phases and milestones, the 3-week cycle, every
/// drill with its gate and streak, and the start date.
library;

import 'package:cs2_coach/data/logic.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/ui/common.dart';
import 'package:cs2_coach/ui/fit.dart';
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
    final small = Theme.of(context).textTheme.bodySmall;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: AppSpacing.xs),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Section(
            'Year',
            trailing: TextButton.icon(
              key: const ValueKey('start-date'),
              onPressed: () => _pickStart(context, plan),
              icon: const Icon(Icons.event),
              label: Text('From ${plan.startDate}'),
            ),
            children: [
              for (var i = 0; i < plan.phases.length; i += 2)
                Row(
                  children: [
                    for (final p in plan.phases.skip(i).take(2))
                      Expanded(
                        child: AppCard(
                          selected: identical(p, c.phase),
                          margin: const EdgeInsets.all(AppSpacing.xs / 2),
                          padding: const EdgeInsets.symmetric(
                            horizontal: AppSpacing.sm,
                            vertical: AppSpacing.xs,
                          ),
                          onTap: () => showSheet(
                            context,
                            '${p.name} · ${p.target}',
                            [Text('Months ${p.months}'), Text(p.goal)],
                          ),
                          // Opens the goal: 44 px high with the padding.
                          child: ConstrainedBox(
                            constraints: const BoxConstraints(minHeight: 36),
                            child: Text(
                              'M${p.months} ${p.name} ${p.target}',
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: identical(p, c.phase) ? current : small,
                            ),
                          ),
                        ),
                      ),
                  ],
                ),
              if (plan.milestones.isNotEmpty)
                Text(
                  'Milestones: ${[for (final (_, r) in plan.milestones) //
                  '${fmt(r / 1000)}k'].join(' · ')}',
                  style: small,
                ),
            ],
          ),
          Section(
            'Cycle',
            trailing: Text('Cycle ${c.cycle}'),
            children: [
              Row(
                children: [
                  for (final (i, w) in plan.cycleWeeks.indexed)
                    Expanded(
                      child: Padding(
                        padding: EdgeInsets.only(left: i == 0 ? 0 : 4),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              '${i + 1} ${w.name.replaceAll(' week', '')}',
                              style: c.started && i == c.cycleWeek
                                  ? current
                                  : null,
                            ),
                            Text(
                              [
                                for (final h in [
                                  w.drillsH,
                                  w.gamesH,
                                  w.reviewH,
                                ])
                                  hm(h * 60),
                              ].join(' + '),
                              style: small,
                            ),
                          ],
                        ),
                      ),
                    ),
                ],
              ),
              Wrap(
                spacing: AppSpacing.md,
                children: [
                  for (final (icon, word) in const [
                    (Icons.fitness_center, 'Drills'),
                    (Icons.sports_esports, 'Games'),
                    (Icons.rate_review, 'Review'),
                  ])
                    Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(icon, size: 16),
                        const SizedBox(width: AppSpacing.xs),
                        Text(word, style: small),
                      ],
                    ),
                ],
              ),
            ],
          ),
          Expanded(
            child: Section(
              'Drills',
              fill: true,
              trailing: Text('Gate ×${plan.passStreak}'),
              children: [
                Expanded(
                  child: FitList(
                    count: plan.drills.length,
                    extent: 52,
                    item: (context, i) => _drill(context, plan.drills[i], st),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _drill(BuildContext context, Drill d, CoachState st) {
    final g = gateStatus(d, st.sessions, st.plan.passStreak);
    final partOf = [
      for (final x in st.plan.drills)
        if (x.leadIn == d.id) x.name,
    ];
    const days = [
      'Monday',
      'Tuesday',
      'Wednesday',
      'Thursday',
      'Friday',
      'Saturday',
      'Sunday',
    ];
    final kind = d.off
        ? 'Off'
        : d.weeklyDay != null
        ? '⟳ ${days[d.weeklyDay!]}'
              '${d.weeklyMinutes == null ? '' : ' · ${d.weeklyMinutes}′'}'
        : partOf.isNotEmpty
        ? 'Lead-in: ${partOf.join(' · ')}'
        : d.warmup
        ? 'Warm-up'
        : g.passed
        ? 'Passed'
        : 'Rotation';
    final streak = '${g.streak}/${st.plan.passStreak}';
    InlineSpan mark(IconData icon) => WidgetSpan(
      alignment: PlaceholderAlignment.middle,
      child: Padding(
        padding: const EdgeInsets.only(
          left: AppSpacing.sm,
          right: AppSpacing.xs,
        ),
        child: Icon(icon, size: 14),
      ),
    );
    return ListTile(
      contentPadding: EdgeInsets.zero,
      leading: Icon(
        g.passed ? Icons.verified : Icons.lock_open,
        color: g.passed ? context.statusColors.success : null,
      ),
      title: Text(d.name, maxLines: 1, overflow: TextOverflow.ellipsis),
      subtitle: Text.rich(
        TextSpan(
          text: kind,
          children: [
            mark(Icons.local_fire_department),
            TextSpan(text: streak),
            if (g.last != null) ...[
              mark(Icons.history),
              TextSpan(text: fmt(g.last)),
              mark(Icons.emoji_events),
              TextSpan(text: fmt(g.best)),
            ],
          ],
        ),
        maxLines: 1,
        overflow: TextOverflow.ellipsis,
      ),
      onTap: () => showSheet(context, d.name, [
        Text(kind),
        Text('Gate: ${d.gate}'),
        Wrap(
          spacing: AppSpacing.md,
          children: [
            if (g.passedOn case final on?) Text('Passed $on'),
            Text('Streak $streak'),
            if (g.last != null) ...[
              Text('Last ${fmt(g.last)}'),
              Text('Best ${fmt(g.best)}'),
            ],
          ],
        ),
        const SizedBox(height: AppSpacing.sm),
        Text(d.how),
      ]),
    );
  }

  Future<void> _pickStart(BuildContext context, Plan plan) async {
    final now = DateTime.parse(plan.startDate);
    final day = await showDatePicker(
      context: context,
      initialDate: now,
      firstDate: DateTime(2024),
      lastDate: DateTime(2035),
      helpText: 'Start',
    );
    if (day == null || !context.mounted) return;
    final iso = day.toIso8601String().substring(0, 10);
    await runAction(
      context,
      () => store.act('settings', {'start_date': iso}),
      done: 'Start: $iso',
    );
  }
}
