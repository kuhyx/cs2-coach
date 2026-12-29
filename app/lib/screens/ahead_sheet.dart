/// The next days' drills, to play ahead (kuhy, 2026-12-17: "do drills that
/// are scheduled for future, doing them so should grant me the time/credits in
/// future automatically"). A session started here is done on its plan day;
/// the lock banks its minutes for the days after.
library;

import 'package:cs2_coach/data/logic.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/phone/drills.dart';
import 'package:cs2_coach/phone/phone_screen.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/ui/common.dart';
import 'package:cs2_coach/ui/fit.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

const _weekdays = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

/// "Fri 18 Dec" style label of an ISO day.
String dayLabel(String iso) {
  final d = DateTime.parse(iso);
  const months = 'JanFebMarAprMayJunJulAugSepOctNovDec';
  final m = months.substring((d.month - 1) * 3, d.month * 3);
  return '${_weekdays[d.weekday - 1]} ${d.day} $m';
}

/// The play-ahead button for the drills header: opens the next days' drills.
class AheadButton extends StatelessWidget {
  /// The button over [store]'s state.
  const new(this.store, {super.key});

  /// The coach.
  final CoachStore store;

  @override
  Widget build(BuildContext context) {
    final st = store.state!;
    final days = aheadPlan(
      st.plan,
      st.sessions,
      st.today,
      owed: st.owed,
      played: st.played,
    );
    return IconButton(
      key: const ValueKey('ahead'),
      tooltip: "Play ahead: the next days' drills",
      icon: const Icon(Icons.calendar_month),
      onPressed: days.isEmpty
          ? null
          : () => showSheet(context, 'Play ahead', [
              const Text(
                'Its minutes are banked for the days after. A day played is '
                'done (✓); minutes the lock still wants there, any drill pays.',
              ),
              Flexible(
                child: SingleChildScrollView(
                  child: Column(
                    children: [
                      for (final (day, items) in days)
                        Padding(
                          padding: const EdgeInsets.only(top: 8),
                          child: Row(
                            children: [
                              SizedBox(width: 96, child: Text(dayLabel(day))),
                              Expanded(
                                child: Wrap(
                                  spacing: 8,
                                  runSpacing: 4,
                                  children: [
                                    for (final it in items) ...[
                                      _chip(context, st, day, it),
                                      ?_phone(context, day, it),
                                    ],
                                  ],
                                ),
                              ),
                            ],
                          ),
                        ),
                    ],
                  ),
                ),
              ),
            ]),
    );
  }

  Widget _chip(BuildContext context, CoachState st, String day, TodayItem it) =>
      it.drilled
      // played for that day: done, not offered again (kuhy, 2026-12-18: "a
      // checkmark and Rule Deathmatch 90/90′ done")
      ? Tooltip(
          message: [
            'Played for ${dayLabel(day)}',
            if (it.owed > 0) 'the lock still wants ${it.owed}′ (any drill)',
          ].join(': '),
          child: AppPill(
            '${it.drill.name} ${it.played}/${it.full}′ done',
            key: ValueKey('ahead-$day-${it.drill.id}'),
            tone: AppPillTone.success,
            icon: Icons.check_circle,
          ),
        )
      : ActionChip(
          key: ValueKey('ahead-$day-${it.drill.id}'),
          tooltip: [
            'Play it now for ${dayLabel(day)}',
            if (it.owed > 0) 'the lock still wants ${it.owed}′',
          ].join(': '),
          avatar: const Icon(Icons.play_arrow),
          label: Text(
            '${it.drill.name} ${it.minutes}′'
            '${it.played > 0 ? ' (${it.played}′ played)' : ''}',
          ),
          onPressed: st.active != null
              ? null
              : () async {
                  Navigator.pop(context);
                  await runAction(
                    context,
                    () =>
                        store.act('start', {'drill': it.drill.id, 'day': day}),
                    done: 'Starting ${it.drill.name} for ${dayLabel(day)}',
                  );
                },
        );

  /// [it] on the phone, for [day] too: its phone version, or the phone's own
  /// drills when it needs the game; null when the day is done.
  Widget? _phone(BuildContext context, String day, TodayItem it) => it.drilled
      ? null
      : ActionChip(
          key: ValueKey('ahead-phone-$day-${it.drill.id}'),
          tooltip: PhoneDrill.versionOf(it.drill.id) != null
              ? 'Play it here for ${dayLabel(day)}, without CS2'
              : 'Play a phone drill for ${dayLabel(day)}, without CS2',
          avatar: const Icon(Icons.phone_android),
          label: const Text('Here'),
          onPressed: () => openPhoneFor(context, store, it.drill.id, day: day),
        );
}
