/// Today's week card: the plan week's drill, game and review hours, each
/// with what counts and how to fill it (kuhy, 2026-12-18: "the coach GUI
/// does a very poor job of explaining on how to fill the review hours").
library;

import 'dart:math' as math;

import 'package:cs2_coach/data/logic.dart';
import 'package:cs2_coach/data/state.dart';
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
    'it opens your newest match with a round left. Tap a round: it tells you '
    'how to open it in CS2 (Watch → Your Matches, then a console command that '
    'jumps to 5 s before it). Write what you will do instead and press Done. '
    'The time spent counts, 15 min at most per round.';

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
    final drills = st.played.entries
        .where((e) => inWeek(e.key))
        .expand((e) => e.value.entries)
        .where((e) => e.key != 'match')
        .fold(0, (n, e) => n + e.value);
    // every match the coach fetched counts, Premier or not (kuhy, 2026-12-18:
    // "regular ranked ones, the ones on mirage and de dust 2")
    final games = st.matches
        .where((m) => inWeek(m.date))
        .fold(0, (n, m) => n + m.minutes);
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
            // the game hours an open gate cuts go to drills: the lock's
            // daily minutes stay the same (kuhy, 2026-12-19: "maybe we should
            // move those game hours to drill hours")
            _cell(
              context,
              'Drills',
              drills / 60,
              (week?.drillsH ?? 0) + (week?.gamesH ?? 0) - gamesH,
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
    final done = {for (final r in st.roundReviews) '${r.match}@${r.tick}'};
    MatchSummary? newest;
    var left = 0;
    for (final m in st.matches) {
      final open = m.flaggedTicks.where((t) => !done.contains('${m.id}@$t'));
      if (open.isEmpty) continue;
      left += open.length;
      newest = m;
    }
    return newest == null ? null : (newest, left);
  }

  static Widget _cell(
    BuildContext context,
    String label,
    double hours,
    double target, {
    String? how,
  }) => Expanded(
    child: InkWell(
      key: ValueKey('week-$label'),
      onTap: how == null ? null : () => showSheet(context, label, [Text(how)]),
      child: Padding(
        padding: const EdgeInsets.only(
          top: AppSpacing.xs,
          right: AppSpacing.sm,
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              '$label ${fmt(hours)}/${fmt(target)} h${how == null ? '' : ' ⓘ'}',
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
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
