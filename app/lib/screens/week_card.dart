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

/// What counts as games.
const gamesHow =
    'Every ranked match counts, Premier or not: Competitive (Mirage, Dust 2, '
    '…), Premier and Wingman. Queue it any way you like: the coach sees it '
    "live and it pays the lock's minutes, no ▶ needed (minutes you play, with "
    'keys or mouse). The lock asks for game minutes on its own, which drills '
    "can't pay: half the week's games by Saturday night, the rest on "
    "Sunday (Monday if Sunday falls short); 1 h a week until every drill's "
    "gate is passed. This count is each match's "
    'length, from its demo, fetched after the match. Only matches Valve '
    'lists as yours count: one the coach missed live is added from that '
    'list, and a demo you watch or a game you host (bots) is taken back.';

/// How review hours are filled.
const reviewHow =
    'Review = watching the rounds the coach flagged in your matches. Tap '
    '"Review" at the top right of this card (or Matches → a match → Rounds): '
    'it opens your newest match with a round left. Tap a round: its 2D '
    'replay opens right there, paused just before it, with stops and '
    'questions. Write what you will do instead and press Done. Only the '
    'time you are at it counts: the replay playing, or you did something in '
    'the last minute, with the page in front. No cap.';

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
        Text(
          'Cycle ${c.cycle} · ${c.cycleWeek + 1}/${st.plan.cycleWeeks.length}'
          '${c.phase == null ? '' : ' · Month ${c.month}: ${c.phase!.name} '
                    '(${c.phase!.target}). ${c.phase!.goal}'}',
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
      label: 'Hours (1-40)',
      hint:
          '0: plan ${hm(plan ?? 0)}'
          '${paid == 0 ? '' : '\nBanked ${hm(paid)}'}',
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
    String? how,
    VoidCallback? onTap,
  }) => Expanded(
    child: AppCard(
      key: ValueKey('week-$label'),
      margin: const EdgeInsets.only(right: AppSpacing.xs),
      padding: const EdgeInsets.symmetric(horizontal: AppSpacing.xs),
      onTap:
          onTap ??
          (how == null ? null : () => showSheet(context, label, [Text(how)])),
      child: Column(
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
                  Icon(how == null ? Icons.edit : Icons.info_outline, size: 16),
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
  );
}
