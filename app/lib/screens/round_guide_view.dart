/// The guided part of a round's review (coach/roundguide.py): the stops that
/// seek the replay above and the questions, each answered by him before the
/// coach shows what the demo says (kuhy, 2026-12-18: "I dont really know what
/// to do while watching, I expcetd coach to support me in that"), or at once
/// when he is not sure (kuhy, 2026-12-19: "and what if I do not know answer
/// to the question").
library;

import 'package:cs2_coach/data/round_guide.dart';
import 'package:design_system/design_system.dart';
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

/// A button that copies a demo console command.
class CopyCommand extends StatelessWidget {
  /// Copies [cmd]; [id] keys its button.
  const new(this.cmd, {this.id, super.key});

  /// The console command.
  final String cmd;

  /// Its button's key.
  final Key? id;

  @override
  Widget build(BuildContext context) => Align(
    alignment: Alignment.centerLeft,
    child: OutlinedButton.icon(
      key: id,
      onPressed: () async {
        await Clipboard.setData(ClipboardData(text: cmd));
        if (context.mounted) showToast(context, 'Copied: $cmd');
      },
      icon: const Icon(Icons.copy),
      label: Text(cmd),
    ),
  );
}

/// The CS2 way, collapsed: [how] to open the demo, then each (what, console
/// command) of [cmds] to copy; [ids] key the copy buttons.
class InCs2 extends StatelessWidget {
  /// The section.
  const new({
    required this.how,
    required this.cmds,
    this.ids = const [],
    super.key,
  });

  /// How to open the match's demo in CS2.
  final String how;

  /// (what it shows, the console command).
  final List<(String, String)> cmds;

  /// The copy buttons' keys, in order.
  final List<Key> ids;

  @override
  Widget build(BuildContext context) => ExpansionTile(
    key: const ValueKey('in-cs2'),
    title: const Text('Watch it in CS2 instead'),
    tilePadding: EdgeInsets.zero,
    childrenPadding: const EdgeInsets.only(bottom: AppSpacing.sm),
    expandedCrossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Text(how),
      const Text('Press ~ and paste a command into the console.'),
      for (final (i, (what, cmd)) in cmds.indexed)
        if (cmd.isNotEmpty) ...[
          if (what.isNotEmpty) Text(what),
          CopyCommand(cmd, id: i < ids.length ? ids[i] : null),
        ],
      const Text(
        'demo_pause / demo_resume stop and go; demo_timescale 1 is '
        'normal speed again.',
      ),
    ],
  );
}

/// '5 s before' of [t] seconds from the moment.
String fromMoment(double t) =>
    '${t.abs().toStringAsFixed(t % 1 == 0 ? 0 : 1)} s '
    '${t <= 0 ? 'before' : 'after'}';

/// The stops and questions of [guide]; a stop or a "Not sure" calls [onSeek].
class RoundGuideView extends StatefulWidget {
  /// Shows [guide].
  const new({
    required this.guide,
    required this.onSeek,
    this.answers,
    super.key,
  });

  /// The round's guide.
  final RoundGuide guide;

  /// Seeks the replay to a stop.
  final ValueChanged<GuideJump> onSeek;

  /// Where his answers go, so the review saves them; null: kept here.
  final GuideAnswers? answers;

  @override
  State<RoundGuideView> createState() => _RoundGuideState();
}

class _RoundGuideState extends State<RoundGuideView> {
  late final GuideAnswers _answers = widget.answers ?? GuideAnswers();
  Map<int, int> get _picked => _answers.picked;
  Set<int> get _unsure => _answers.unsure;

  @override
  Widget build(BuildContext context) {
    final g = widget.guide;
    final theme = Theme.of(context).textTheme;
    final setting = [
      if (g.myGun.isNotEmpty)
        'your ${g.myGun}${g.myHp == null ? '' : ', ${g.myHp} HP'}',
      if (g.hisGun.isNotEmpty) 'his ${g.hisGun}',
      if (g.nades.isNotEmpty) 'you threw: ${g.nades.join(', ')}',
    ];
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (g.jumps.isNotEmpty) ...[
          Text('Stop at each, in order', style: theme.titleSmall),
          for (final (i, j) in g.jumps.indexed)
            Align(
              alignment: Alignment.centerLeft,
              child: TextButton.icon(
                key: ValueKey('jump-$i'),
                onPressed: () => widget.onSeek(j),
                icon: Icon(j.quarter ? Icons.slow_motion_video : Icons.pause),
                label: Text('${i + 1}. ${j.label}'),
              ),
            ),
        ],
        if (setting.isNotEmpty) Text(setting.join(' · ')),
        const SizedBox(height: AppSpacing.md),
        Text('Answer from what you saw', style: theme.titleSmall),
        for (final (i, q) in g.questions.indexed) ...[
          const SizedBox(height: AppSpacing.sm),
          Text(q.q),
          Wrap(
            spacing: AppSpacing.sm,
            children: [
              for (final (k, o) in q.options.indexed)
                ChoiceChip(
                  key: ValueKey('q$i-$k'),
                  label: Text(o),
                  selected: _picked[i] == k,
                  onSelected: (_) => setState(() => _picked[i] = k),
                ),
              ActionChip(
                key: ValueKey('q$i-unsure'),
                avatar: const Icon(Icons.help_outline),
                label: const Text('Not sure'),
                onPressed: () => _notSure(i, q),
              ),
            ],
          ),
          if (_picked[i] case final k?) _verdict(q, k),
          if (_unsure.contains(i) && _picked[i] == null) _help(q),
        ],
      ],
    );
  }

  void _notSure(int i, GuideQuestion q) {
    setState(() => _unsure.add(i));
    if (widget.guide.stopOf(q) case final s?) widget.onSeek(s);
  }

  Widget _help(GuideQuestion q) {
    final a = q.answer;
    final stop = widget.guide.stopOf(q) ?? widget.guide.jumps.firstOrNull;
    final at = stop == null
        ? 'the moment'
        : stop.name.isEmpty
        ? fromMoment(stop.t)
        : '"${stop.name}"';
    return Text(
      [
        if (a != null)
          'The demo says ${q.options[a]}${q.why.isEmpty ? '' : ': ${q.why}'}.',
        if (q.hint.isNotEmpty) 'Look at: ${q.hint}.',
        if (a == null && q.hint.isEmpty) 'Watch the replay at $at, then pick.',
      ].join(' '),
      style: TextStyle(color: Theme.of(context).colorScheme.onSurfaceVariant),
    );
  }

  Widget _verdict(GuideQuestion q, int k) {
    final a = q.answer;
    if (a == null) {
      return const Text('No right answer here: write what you saw below.');
    }
    return Text(
      a == k ? 'Right: ${q.why}' : 'The demo says ${q.options[a]}: ${q.why}',
      style: TextStyle(color: a == k ? AppPalette.success : AppPalette.danger),
    );
  }
}
