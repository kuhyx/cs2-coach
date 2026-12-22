/// Reviewing one flagged round of a match: its 2D replay right here, paused
/// at the set-up before the moment (kuhy, 2026-12-19: "why make me go to
/// demo in the first place if the cs2 coach can download and record it
/// itself?"), the guide's stops and questions, and what he will do instead.
/// Only his active time on it counts toward the week's review hours
/// (review_clock.dart).
library;

import 'package:cs2_coach/data/metrics.dart';
import 'package:cs2_coach/data/round_guide.dart';
import 'package:cs2_coach/data/round_review.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/map/match_map.dart';
import 'package:cs2_coach/map/replay_view.dart';
import 'package:cs2_coach/screens/review_clock.dart';
import 'package:cs2_coach/screens/review_feedback.dart';
import 'package:cs2_coach/screens/round_confirm.dart';
import 'package:cs2_coach/screens/round_guide_view.dart';
import 'package:cs2_coach/services/player_scope.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/site_app.dart';
import 'package:cs2_coach/ui/common.dart';
import 'package:cs2_coach/video/round_clip.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// A window this wide puts the replay left and the questions right.
const reviewWide = 900.0;

/// The demo's ticks a second.
const tickRate = 64;

/// The review of one flagged moment of [match].
class ReviewRoundScreen extends StatefulWidget {
  /// Reviews the moment at [tick] (round [round], at [place], flagged for
  /// [why]; [cmd] jumps the demo there; [guide]: its stops and questions;
  /// [moment]: the tick of the death it is about, by default 5 s after
  /// [tick], as coach/analyze.py flags a death).
  const new({
    required this.store,
    required this.match,
    required this.round,
    required this.place,
    required this.why,
    required this.cmd,
    required this.tick,
    this.guide,
    this.moment,
    this.clip,
    this.clipStatus,
    super.key,
  });

  /// The coach.
  final CoachStore store;

  /// The path of its first-person clip, null while not recorded.
  final String? clip;

  /// Why the clip is not recorded yet and when it was tried last.
  final String? clipStatus;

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

  /// The demo tick of the death it is about, null: [tick] + 5 s.
  final int? moment;

  @override
  State<ReviewRoundScreen> createState() => _ReviewRoundState();
}

class _ReviewRoundState extends State<ReviewRoundScreen> {
  final _clock = ReviewClock();
  final _replay = ReplayController();
  final _note = TextEditingController();
  final _answers = GuideAnswers();

  /// His No to the guide's "Same as round X?", null while not answered.
  bool? _same;

  /// His latest review of this round, null when he has none.
  RoundReview? get _earlier => reviewOf(
    widget.store.state!.roundReviews,
    widget.match.id,
    widget.tick,
    widget.round,
  );

  @override
  void initState() {
    super.initState();
    // reopened: his earlier note to edit or add to, not a blank field
    _note.text = _earlier?.note ?? '';
    _note.addListener(() {
      _clock.input();
      setState(() {});
    });
  }

  @override
  void dispose() {
    _note.dispose();
    _replay.dispose();
    _clock.dispose();
    super.dispose();
  }

  void _seek(GuideJump j) =>
      _replay.seek(j.t, speed: j.quarter ? 0.25 : 1, play: j.quarter);

  /// His answer to the guide's confirm: Yes saves it as the earlier round,
  /// No opens the whole guide.
  Future<void> _confirm(bool same) async {
    if (same) {
      await _done(yes: true);
    } else {
      setState(() => _same = false);
    }
  }

  Future<void> _done({bool yes = false}) async {
    final w = widget;
    final s = _clock.seconds;
    final g = w.guide;
    final c = g?.confirm;
    final ok = await runAction(
      context,
      () => w.store.act('review', {
        'match': w.match.id,
        'tick': w.tick,
        'round': w.round,
        'note': yes ? c!.note : _note.text.trim(),
        'seconds': s,
        'date': w.store.state!.today,
        // his pick per question next to the demo's: Claude reads them
        'answers': [
          if (c != null && (yes || _same == false)) c.answer(same: yes),
          if (g != null && !yes) ..._answers.toJson(g),
        ],
      }),
      done: siteApp
          ? 'Reviewed: ${(s / 60).ceil()} min counted.'
          : 'Reviewed: ${(s / 60).ceil()} min counted. Claude is reading it.',
    );
    if (ok && mounted) Navigator.pop(context);
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text('Review round ${widget.round}')),
    body: ActiveTime(
      clock: _clock,
      playing: () => _replay.playing,
      child: LayoutBuilder(
        builder: (context, box) {
          const pad = EdgeInsets.all(AppSpacing.md);
          if (box.maxWidth >= reviewWide) {
            return Padding(
              padding: pad,
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Expanded(flex: 3, child: Column(children: _watch(null))),
                  const SizedBox(width: AppSpacing.md),
                  Expanded(flex: 2, child: ListView(children: _review())),
                ],
              ),
            );
          }
          final side = box.maxWidth - pad.horizontal;
          return ListView(
            padding: pad,
            children: [
              ..._watch(side.clamp(200, 520) + 140),
              const SizedBox(height: AppSpacing.md),
              ..._review(),
            ],
          );
        },
      ),
    ),
  );

  /// What he watches: the replay, [height] tall, or filling the column
  /// when null. A further player (a clip of the round) goes after it.
  List<Widget> _watch(double? height) {
    final w = widget;
    final replay = MatchMap(
      store: w.store,
      id: w.match.id,
      map: w.match.map,
      round: w.round,
      tick: w.moment ?? w.tick + 5 * tickRate,
      start: w.guide?.jumps.firstOrNull?.t ?? -5,
      controller: _replay,
    );
    final player = PlayerScope.maybeOf(context);
    return [
      if (height == null)
        Expanded(child: replay)
      else
        SizedBox(height: height, child: replay),
      // the clips are recorded on the PC
      if (player != null && !siteApp) ...[
        const SizedBox(height: AppSpacing.sm),
        // the coach's newest word on this round's clip, not the state the
        // screen was opened with: the recording runs while he watches
        ListenableBuilder(
          listenable: w.store,
          builder: (context, _) {
            final live = [
              ...?w.store.state?.matches,
              w.match,
            ].firstWhere((m) => m.id == w.match.id).clipAt(w.tick);
            final clip = live.clip;
            final source = clip == null ? null : w.store.clipSource(clip);
            return RoundClip(
              key: ValueKey(clip),
              player: player,
              uri: source?.uri,
              headers: source?.headers ?? const {},
              status: live.status,
              progress: live.progress,
              onRecord: () =>
                  w.store.api.post('clip_now', {'match': w.match.id}),
              onChanged: w.store.refresh,
            );
          },
        ),
      ],
    ];
  }

  /// What he answers and writes.
  List<Widget> _review() {
    final w = widget;
    final m = w.match;
    final earlier = _earlier;
    final g = w.guide;
    final title = Text(
      w.place.isEmpty ? w.why : '${w.why}, at ${w.place}',
      style: Theme.of(context).textTheme.titleMedium,
    );
    // a kind he reads right: one question before the rest (reopened: all)
    if (g?.confirm case final c? when _same == null && earlier == null) {
      return [
        title,
        const SizedBox(height: AppSpacing.sm),
        RoundConfirm(confirm: c, onAnswer: _confirm),
      ];
    }
    return [
      title,
      const SizedBox(height: AppSpacing.sm),
      if (g != null)
        RoundGuideView(guide: g, onSeek: _seek, answers: _answers)
      else ...[
        const Text(
          'The replay is paused 5 s before it. Watch it twice: once '
          'following you, once following the killer. Where was your team, '
          'did you stop before shooting, what utility could have helped?',
        ),
        Align(
          alignment: Alignment.centerLeft,
          child: TextButton.icon(
            key: const ValueKey('back-to-it'),
            onPressed: () => _seek(const GuideJump(t: -5)),
            icon: const Icon(Icons.replay),
            label: const Text('Back to 5 s before'),
          ),
        ),
      ],
      if (!siteApp)
        InCs2(
          how:
              'In CS2: Watch → Your Matches → ${mapName(m.map)}, ${m.date} → '
              'Watch.',
          cmds: [
            if (g == null || g.jumps.isEmpty)
              ('', w.cmd)
            else
              for (final j in g.jumps) (j.label, j.cmd),
          ],
          ids: [
            if (g == null || g.jumps.isEmpty)
              const ValueKey('copy-cmd')
            else
              for (var i = 0; i < g.jumps.length; i++) ValueKey('copy-$i'),
          ],
        ),
      const SizedBox(height: AppSpacing.sm),
      const Text('Write what you will do instead next time.'),
      const SizedBox(height: AppSpacing.sm),
      if (earlier != null)
        Text(
          'Reviewed ${earlier.date}: your answer is below, edit it or add '
          'to it.',
          key: const ValueKey('reviewed'),
        ),
      // Claude's read of it, fresh from the state poll
      ListenableBuilder(
        listenable: w.store,
        builder: (_, _) => switch (_earlier?.feedback) {
          final f? => Padding(
            padding: const EdgeInsets.symmetric(vertical: AppSpacing.sm),
            child: ReviewFeedback(f),
          ),
          _ => const SizedBox.shrink(),
        },
      ),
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
      ListenableBuilder(
        listenable: _clock,
        builder: (_, _) => Text(
          'Counted: ${_clock.minutes} min. Only time you are at it counts '
          "toward the week's review hours: the replay playing, or you did "
          'something in the last minute, with this page in front.',
        ),
      ),
      const SizedBox(height: AppSpacing.sm),
      FilledButton(
        key: const ValueKey('review-done'),
        onPressed: _note.text.trim().isEmpty ? null : _done,
        child: const Text('Done'),
      ),
    ];
  }
}
