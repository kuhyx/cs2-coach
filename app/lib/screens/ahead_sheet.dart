/// The next days' drills, to play ahead (kuhy, 2026-12-17: "do drills that
/// are scheduled for future, doing them so should grant me the time/credits in
/// future automatically"). A session started here is done on its plan day;
/// the lock banks its minutes for the days after.
library;

import 'package:cs2_coach/data/logic.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/data/weekfill.dart';
import 'package:cs2_coach/phone/drills.dart';
import 'package:cs2_coach/phone/phone_screen.dart';
import 'package:cs2_coach/screens/catch_up.dart';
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
      left: st.drillsLeft,
    );
    // the drills not done on days gone by: in the week's rest too
    final missed = missedPlan(
      st.plan,
      st.sessions,
      st.today,
      owed: st.owed,
      played: st.played,
      left: st.drillsLeft,
    );
    final left = st.drillsLeft[st.today];
    // the week's rest, as the week card and the lock count it
    final title = left == null ? 'Ahead' : 'Ahead ${hm(left)}';
    return MergeSemantics(
      child: AppTip(
        word: 'Ahead',
        demo: AppDemo.later,
        child: IconButton(
          key: const ValueKey('ahead'),
          icon: const Icon(Icons.calendar_month),
          onPressed: days.isEmpty
              ? null
              : () => showSheet(context, title, [
                  Column(
                    children: [
                      for (final MapEntry(key: day, value: chip)
                          in catchUpChips(context, store, sheet: true).entries)
                        _row(day, [chip]),
                      for (final (day, items) in days)
                        _row(day, [
                          for (final it in items) ...[
                            _chip(context, st, day, it, missed[day]?.$2),
                            if (!_paid(it, missed[day]?.$2))
                              ?_phone(context, day, it),
                            ?_wants(day, it),
                          ],
                        ]),
                    ],
                  ),
                ]),
        ),
      ),
    );
  }

  Widget _row(String day, List<Widget> what) => Padding(
    padding: const EdgeInsets.only(top: 8),
    child: Row(
      children: [
        SizedBox(width: 96, child: Text(dayLabel(day))),
        Expanded(child: Wrap(spacing: 8, runSpacing: 4, children: what)),
      ],
    ),
  );

  /// Whether nothing of [it]'s day is left to play: the bank paid it, and the
  /// week wants no minutes of it ([missed]) either.
  static bool _paid(TodayItem it, int? missed) =>
      it.done && !it.drilled && missed == null;

  /// [it] of [day]; [missed]: what the week still wants of a day the bank
  /// pays.
  Widget _chip(
    BuildContext context,
    CoachState st,
    String day,
    TodayItem it,
    int? missed,
  ) => it.drilled
      // played for that day: done, not offered again (kuhy, 2026-12-18: "a
      // checkmark and Rule Deathmatch 90/90′ done")
      ? Tooltip(
          message: 'Played ${dayLabel(day)}',
          child: Row(
            key: ValueKey('ahead-$day-${it.drill.id}'),
            mainAxisSize: MainAxisSize.min,
            spacing: AppSpacing.xs,
            children: [
              Icon(
                Icons.check_circle,
                size: 16,
                color: context.statusColors.success,
              ),
              Flexible(
                child: Text('${it.drill.name} ${it.played}/${it.full}′ done'),
              ),
            ],
          ),
        )
      : _paid(it, missed)
      // nothing to start (kuhy, 2026-12-30: "if it is ALREADY PAID ... WHY ...
      // am I able to click on it"), so no minutes to add up either
      ? Row(
          key: ValueKey('ahead-$day-${it.drill.id}'),
          mainAxisSize: MainAxisSize.min,
          spacing: AppSpacing.xs,
          children: [
            Icon(
              Icons.check_circle,
              size: 16,
              color: context.statusColors.success,
            ),
            Flexible(child: Text('${it.drill.name}: paid')),
          ],
        )
      : ActionChip(
          key: ValueKey('ahead-$day-${it.drill.id}'),
          tooltip: 'Play ${dayLabel(day)}${it.owed > 0 ? ' ${it.owed}′' : ''}',
          avatar: const Icon(Icons.play_arrow),
          label: Text(
            '${it.drill.name} ${missed ?? it.minutes}′'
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
                    done: 'Starting ${it.drill.name}, ${dayLabel(day)}',
                  );
                },
        );

  /// The minutes the lock still wants for a [day] whose drill is done (any
  /// drill pays them); null when it wants none.
  Widget? _wants(String day, TodayItem it) => it.drilled && it.owed > 0
      ? Tooltip(
          message: 'Owed',
          child: Row(
            key: ValueKey('ahead-owed-$day'),
            mainAxisSize: MainAxisSize.min,
            spacing: AppSpacing.xs,
            children: [
              const Icon(Icons.lock_outline, size: 16),
              Flexible(child: Text('${it.owed}′')),
            ],
          ),
        )
      : null;

  /// [it] on the phone, for [day] too: its phone version, or the phone's own
  /// drills when it needs the game; null when the day is done.
  Widget? _phone(BuildContext context, String day, TodayItem it) => it.drilled
      ? null
      : ActionChip(
          key: ValueKey('ahead-phone-$day-${it.drill.id}'),
          tooltip: PhoneDrill.versionOf(it.drill.id) != null
              ? 'Phone ${dayLabel(day)}'
              : 'Swap ${dayLabel(day)}',
          avatar: const Icon(Icons.phone_android),
          label: const Text('Here'),
          onPressed: () => openPhoneFor(context, store, it.drill.id, day: day),
        );
}
