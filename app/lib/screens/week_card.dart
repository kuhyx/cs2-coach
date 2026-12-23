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
    final drills =
        weekPlayed(st.plan, st.today, st.played) +
        weekCredit(st.plan, st.sessions, st.today);
    // every match the coach fetched counts, Premier or not (kuhy, 2026-12-18:
    // "regular ranked ones, the ones on mirage and de dust 2")
    // what earlier weeks played beyond their hours is moved in: the lock's
    // count (cs2-guard owed, games_carry), never a second copy of its rule
    final games =
        st.matches
            .where((m) => inWeek(m.date))
            .fold(0, (n, m) => n + m.minutes) +
        (st.gamesCarry[st.today] ?? 0);
    final review = st.roundReviews
        .where((r) => inWeek(r.date))
        .fold(0, (n, r) => n + r.seconds);
    final next = _nextReview(st);
    final gamesH = gamesHours(st.plan, st.sessions, st.today);
    return Section(
      c.started ? (week?.name ?? 'This week') : 'Starts in ${c.daysToStart} d',
      trailing: next == null
          ? null
          : TextButton(
              key: const ValueKey('review-next'),
              // as tall as the title: the card stays short on a phone
              style: TextButton.styleFrom(
                visualDensity: VisualDensity.compact,
                tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                minimumSize: Size.zero,
                padding: const EdgeInsets.symmetric(horizontal: AppSpacing.sm),
              ),
              onPressed: () => Navigator.push(
                context,
                MaterialPageRoute<void>(
                  builder: (_) =>
                      MatchScreen(store: store, match: next.$1, tab: 2),
                ),
              ),
              child: Text('Review (${next.$2} left)'),
            ),
      children: [
        Text(
          'Cycle ${c.cycle} · week ${c.cycleWeek + 1}'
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
              drills / 60,
              (drillMinutes(st.plan, st.sessions, st.today) ?? 0) / 60,
              onTap: () => _setHours(context, c.weekStart),
            ),
            if (week != null) ...[
              _cell(context, 'Games', games / 60, gamesH, how: gamesHow),
              _cell(
                context,
                'Review',
                review / 3600,
                week.reviewH,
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
  static (MatchSummary, int)? _nextReview(CoachState st) {
    MatchSummary? newest;
    var left = 0;
    for (final m in st.matches) {
      final open = m.flaggedKeys.where(
        (k) => reviewOf(st.roundReviews, m.id, k.$1, k.$2) == null,
      );
      if (open.isEmpty) continue;
      left += open.length;
      newest = m;
    }
    return newest == null ? null : (newest, left);
  }

  /// Asks this week's drill hours; 0: the plan's own again. The days left
  /// this week, today on, take the change.
  Future<void> _setHours(BuildContext context, String week) async {
    final st = store.state!;
    final plan = drillMinutes(st.plan, st.sessions, st.today, mine: false);
    final v = await askNumber(
      context,
      title: 'Drill hours this week',
      label: 'Hours (1-40, 0: the plan)',
      hint:
          'The days left this week, today on, change to fit them. '
          "0: the plan's own (${fmt((plan ?? 0) / 60)} h).",
      initial: weekSetting(st.plan, st.today)?.$1,
    );
    if (v == null || !context.mounted) return;
    await runAction(
      context,
      () => store.act('settings', {
        'week': week,
        'week_drills_h': v == 0 ? null : v,
      }),
      done: v == 0
          ? "This week: the plan's drill hours"
          : 'This week: ${fmt(v)} h of drills',
    );
  }

  static Widget _cell(
    BuildContext context,
    String label,
    double hours,
    double target, {
    String? how,
    VoidCallback? onTap,
  }) => Expanded(
    child: InkWell(
      key: ValueKey('week-$label'),
      onTap:
          onTap ??
          (how == null ? null : () => showSheet(context, label, [Text(how)])),
      child: Padding(
        padding: const EdgeInsets.only(
          top: AppSpacing.xs,
          right: AppSpacing.sm,
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Three cells share a phone's width: shrink, so the target shows.
            FittedBox(
              fit: BoxFit.scaleDown,
              child: Text(
                '$label ${fmt(hours)}/${fmt(target)} h'
                '${how == null ? (onTap == null ? '' : ' ✎') : ' ⓘ'}',
                maxLines: 1,
              ),
            ),
            LinearProgressIndicator(
              value: target == 0 ? 0 : math.min(1, hours / target),
            ),
          ],
        ),
      ),
    ),
  );
}
