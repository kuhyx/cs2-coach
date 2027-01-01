/// Today's week card: the plan week's drill, game and review hours, each
/// with what counts and how to fill it (kuhy, 2026-12-18: "the coach GUI
/// does a very poor job of explaining on how to fill the review hours").
library;

import 'dart:math' as math;

import 'package:cs2_coach/data/logic.dart';
import 'package:cs2_coach/data/round_review.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/data/weekhours.dart';
import 'package:cs2_coach/screens/matches_screen.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/ui/common.dart';
import 'package:cs2_coach/ui/fit.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// One row of a cell's sheet: an icon, one word, then a mark and a number
/// when the rule has them (drawn icons: the font lacks ✗ and ↗).
typedef HowRow = (IconData, String, IconData?, String?);

/// What counts as games.
const gamesHow = <HowRow>[
  (Icons.sports_esports, 'Competitive', Icons.check, null),
  (Icons.military_tech, 'Premier', Icons.check, null),
  (Icons.people, 'Wingman', Icons.check, null),
  (Icons.sensors, 'Automatic', null, null),
  (Icons.keyboard, 'Input', null, null),
  (Icons.event, 'Saturday', null, '½'),
  (Icons.event_available, 'Sunday', null, '½'),
  (Icons.update, 'Monday', Icons.redo, null),
  (Icons.lock_open, 'Gates', Icons.close, '1 h'),
  (Icons.timer_outlined, 'Demo', null, null),
  (Icons.verified_outlined, 'Valve', Icons.check, null),
  (Icons.smart_toy_outlined, 'Bots', Icons.close, null),
];

/// How review hours are filled, in the order he does it.
const reviewHow = <HowRow>[
  (Icons.touch_app, 'Review', Icons.north_east, null),
  (Icons.play_circle_outline, 'Replay', null, null),
  (Icons.edit_note, 'Answer', null, null),
  (Icons.check_circle_outline, 'Done', null, null),
  (Icons.timer_outlined, 'Active', null, '60 s'),
  (Icons.all_inclusive, 'Uncapped', null, null),
];

/// The rows of a cell's sheet.
List<Widget> _howRows(List<HowRow> rows) => [
  for (final (icon, word, mark, value) in rows)
    Padding(
      key: ValueKey('how-$word'),
      padding: const EdgeInsets.symmetric(vertical: AppSpacing.xs),
      child: Wrap(
        spacing: AppSpacing.xs,
        crossAxisAlignment: WrapCrossAlignment.center,
        children: [
          Icon(icon),
          Text(word),
          if (mark != null) Icon(mark, size: 16),
          if (value != null) Text(value),
        ],
      ),
    ),
];

/// The week's hours.
class WeekCard extends StatelessWidget {
  /// The week of [store]'s state.
  const new(this.store, {super.key});

  /// The coach.
  final CoachStore store;

  @override
  Widget build(BuildContext context) {
    final st = store.state!;
    final c = cycleInfo(st.plan, st.today);
    final week = c.week;
    bool inWeek(String day) =>
        day.compareTo(c.weekStart) >= 0 && day.compareTo(c.weekEnd) <= 0;
    // the minutes played for the week's days, every drill: the count today's
    // plan and the lock use (kuhy, 2026-12-18: "THE SAME EXACT LOGIC
    // EVERYWHERE"); a match started from the lock is a game, not a drill
    // the days before the plan's start count as done (weekCredit): played,
    // so the target stays the week's own hours (drills + games + review)
    final played =
        weekPlayed(st.plan, st.today, st.played) +
        weekCredit(st.plan, st.sessions, st.today);
    // what the bank pays counts too: the rest is exactly what the lock and
    // the days ahead still ask (kuhy, 2026-12-30: "thats 323 minutes ... but
    // 8.6 - 1.9 is 6.7 (!!!)")
    final asked = drillMinutes(st.plan, st.sessions, st.today) ?? 0;
    final drills = math.max(played, asked - (st.drillsLeft[st.today] ?? asked));
    // every match the coach fetched counts, Premier or not (kuhy, 2026-12-18:
    // "regular ranked ones, the ones on mirage and de dust 2")
    // what earlier weeks played beyond their hours is moved in: the lock's
    // count (cs2-guard owed, games_carry), never a second copy of its rule
    final games =
        st.matches
            .where((m) => inWeek(m.date))
            .fold(0, (n, m) => n + m.minutes) +
        (st.gamesCarry[st.today] ?? 0);
    // the coach's only: what waits on the phone is not counted yet
    final review = st.roundReviews
        .where((r) => inWeek(r.date))
        .fold(0, (n, r) => n + r.seconds);
    final next = _nextReview(st, st.roundReviews);
    final gamesH = gamesHours(st.plan, st.sessions, st.today);
    return Section(
      c.started ? (week?.name ?? 'Week') : 'Starts: ${c.daysToStart} d',
      trailing: next == null
          ? null
          : TextButton(
              key: const ValueKey('review-next'),
              onPressed: () => Navigator.push(
                context,
                MaterialPageRoute<void>(
                  builder: (_) =>
                      MatchScreen(store: store, match: next.$1, tab: 2),
                ),
              ),
              child: Text('Review ${next.$2}'),
            ),
      children: [
        Wrap(
          spacing: AppSpacing.md,
          children: [Text('Cycle ${c.cycle}'), Text('Week ${c.cycleWeek + 1}')],
        ),
        if (c.phase != null)
          Text(
            'Month ${c.month}: ${c.phase!.name} '
            '(${c.phase!.target}). ${c.phase!.goal}',
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
          ),
        Row(
          children: [
            // the week's drill hours: his own for it, else the plan's plus the
            // game hours an open gate cuts (coach/weekhours.py drill_minutes);
            // a tap sets them (kuhy, 2026-12-19: "6 or maybe 9 hrs")
            _cell(
              context,
              'Drills',
              drills,
              asked,
              onTap: () => _setHours(context, c.weekStart, drills - played),
            ),
            if (week != null) ...[
              _cell(context, 'Games', games, gamesH * 60, how: gamesHow),
              _cell(
                context,
                'Review',
                review / 60,
                week.reviewH * 60,
                how: reviewHow,
              ),
            ],
          ],
        ),
      ],
    );
  }

  /// The newest match with a flagged round not reviewed yet, and how many
  /// rounds are left in every match; null when none.
  static (MatchSummary, int)? _nextReview(
    CoachState st,
    List<RoundReview> reviews,
  ) {
    MatchSummary? newest;
    var left = 0;
    for (final m in st.matches) {
      final open = m.flaggedKeys.where(
        (k) => reviewOf(reviews, m.id, k.$1, k.$2) == null,
      );
      if (open.isEmpty) continue;
      left += open.length;
      newest = m;
    }
    return newest == null ? null : (newest, left);
  }

  /// Asks this week's drill hours; 0: the plan's own again. The days left
  /// this week, today on, take the change. [paid]: the bank's minutes in the
  /// count.
  Future<void> _setHours(BuildContext context, String week, int paid) async {
    final st = store.state!;
    final plan = drillMinutes(st.plan, st.sessions, st.today, mine: false);
    final v = await askNumber(
      context,
      title: 'Drills',
      label: '1-40 h',
      hint: '0 → Plan (${hm(plan ?? 0)})',
      note: paid == 0
          ? null
          : Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(Icons.savings_outlined),
                const SizedBox(width: AppSpacing.sm),
                Text('Banked ${hm(paid)}'),
              ],
            ),
      initial: weekSetting(st.plan, st.today)?.$1,
    );
    if (v == null || !context.mounted) return;
    await runAction(
      context,
      () => store.act('settings', {
        'week': week,
        'week_drills_h': v == 0 ? null : v,
      }),
      done: v == 0 ? 'Plan ${hm(plan ?? 0)}' : 'Drills ${hm(v * 60)}',
    );
  }

  static Widget _cell(
    BuildContext context,
    String label,
    num minutes,
    num target, {
    List<HowRow>? how,
    VoidCallback? onTap,
  }) => Expanded(
    child: AppCard(
      key: ValueKey('week-$label'),
      margin: const EdgeInsets.only(right: AppSpacing.xs),
      padding: const EdgeInsets.symmetric(horizontal: AppSpacing.xs),
      onTap:
          onTap ??
          (how == null ? null : () => showSheet(context, label, _howRows(how))),
      // A cell that opens something is a target: 44 px high at least.
      child: ConstrainedBox(
        constraints: BoxConstraints(
          minHeight: how != null || onTap != null ? 44 : 0,
        ),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Three cells share a phone's width: shrink, so the target shows.
            FittedBox(
              fit: BoxFit.scaleDown,
              child: Row(
                children: [
                  Text('$label ${hm(minutes)}/${hm(target)}', maxLines: 1),
                  if (how != null || onTap != null) ...[
                    const SizedBox(width: AppSpacing.xs),
                    Icon(
                      how == null ? Icons.edit : Icons.info_outline,
                      size: 16,
                    ),
                  ],
                ],
              ),
            ),
            LinearProgressIndicator(
              value: target == 0 ? 0 : math.min(1, minutes / target),
            ),
          ],
        ),
      ),
    ),
  );
}
