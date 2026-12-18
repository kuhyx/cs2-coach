/// Reviewing one flagged round of a match: how to watch it, what to look
/// for, and what he will do instead. The time this page is open counts
/// toward the week's review hours (kuhy, 2026-12-18: "the coach GUI does a
/// very poor job of explaining how to fill the review hours").
library;

import 'package:cs2_coach/data/logic.dart';
import 'package:cs2_coach/data/round_guide.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/screens/round_guide_view.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/ui/common.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// The review of one flagged moment of [match].
class ReviewRoundScreen extends StatefulWidget {
  /// Reviews the moment at [tick] (round [round], at [place], flagged for
  /// [why]; [cmd] jumps the demo there; [guide]: its stops and questions).
  const new({
    required this.store,
    required this.match,
    required this.round,
    required this.place,
    required this.why,
    required this.cmd,
    required this.tick,
    this.guide,
    super.key,
  });

  /// The coach.
  final CoachStore store;

  /// The match.
  final MatchSummary match;

  /// Its round.
  final int round;

  /// Where he died.
  final String place;

  /// Why it was flagged.
  final String why;

  /// The console command that jumps the demo there.
  final String cmd;

  /// Its tick.
  final int tick;

  /// Its guided review, null when the coach has no trace of the duel.
  final RoundGuide? guide;

  @override
  State<ReviewRoundScreen> createState() => _ReviewRoundState();
}

class _ReviewRoundState extends State<ReviewRoundScreen> {
  final _clock = Stopwatch()..start();
  final _note = TextEditingController();

  @override
  void initState() {
    super.initState();
    _note.addListener(() => setState(() {}));
  }

  @override
  void dispose() {
    _note.dispose();
    super.dispose();
  }

  Future<void> _done() async {
    final w = widget;
    final ok = await runAction(
      context,
      () => w.store.act('review', {
        'match': w.match.id,
        'tick': w.tick,
        'round': w.round,
        'note': _note.text.trim(),
        'seconds': _clock.elapsed.inSeconds,
        'date': w.store.state!.today,
      }),
      done:
          'Reviewed: ${(_clock.elapsed.inSeconds / 60).ceil()} min '
          'counted',
    );
    if (ok && mounted) Navigator.pop(context);
  }

  @override
  Widget build(BuildContext context) {
    final w = widget;
    final m = w.match;
    final earlier = [
      for (final r in w.store.state!.roundReviews)
        if (r.match == m.id && r.tick == w.tick) r.note,
    ];
    return Scaffold(
      appBar: AppBar(title: Text('Review round ${w.round}')),
      body: ListView(
        padding: const EdgeInsets.all(AppSpacing.md),
        children: [
          Text(
            w.place.isEmpty ? w.why : '${w.why}, at ${w.place}',
            style: Theme.of(context).textTheme.titleMedium,
          ),
          const SizedBox(height: AppSpacing.md),
          Text(
            '1. In CS2: Watch → Your Matches → ${mapName(m.map)}, '
            '${m.date} → Watch.',
          ),
          const Text(
            '2. Press ~ and paste each command below into the console.',
          ),
          if (w.guide case final g?)
            RoundGuideView(guide: g)
          else ...[
            if (w.cmd.isNotEmpty)
              CopyCommand(w.cmd, id: const ValueKey('copy-cmd')),
            const Text(
              'It jumps to 5 s before it. Watch it twice, once from your '
              "view and once from the killer's: where was your team, did "
              'you stop before shooting, what utility could have helped?',
            ),
          ],
          const SizedBox(height: AppSpacing.md),
          const Text('3. Write what you will do instead next time.'),
          const SizedBox(height: AppSpacing.sm),
          for (final n in earlier) Text('Last time: $n'),
          TextField(
            key: const ValueKey('review-note'),
            controller: _note,
            maxLines: 3,
            decoration: const InputDecoration(
              labelText: 'Next time I will…',
              border: OutlineInputBorder(),
            ),
          ),
          const SizedBox(height: AppSpacing.sm),
          const Text(
            "The time this page is open counts toward the week's "
            'review hours (15 min at most per round).',
          ),
          const SizedBox(height: AppSpacing.sm),
          FilledButton(
            key: const ValueKey('review-done'),
            onPressed: _note.text.trim().isEmpty ? null : _done,
            child: const Text('Done'),
          ),
        ],
      ),
    );
  }
}
