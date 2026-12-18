/// The guided part of a round's review (coach/roundguide.py): the demo stops
/// to copy and the questions, each answered by him before the coach shows
/// what the demo says (kuhy, 2026-12-18: "I dont really know what to do while
/// watching, I expcetd coach to support me in that").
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

/// The stops and questions of [guide].
class RoundGuideView extends StatefulWidget {
  /// Shows [guide].
  const new({required this.guide, super.key});

  /// The round's guide.
  final RoundGuide guide;

  @override
  State<RoundGuideView> createState() => _RoundGuideState();
}

class _RoundGuideState extends State<RoundGuideView> {
  final _picked = <int, int>{};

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
        Text('Stop at each, in order', style: theme.titleSmall),
        if (setting.isNotEmpty) Text(setting.join(' · ')),
        for (final (i, (label, cmd)) in g.jumps.indexed) ...[
          Text('${i + 1}. $label'),
          CopyCommand(cmd, id: ValueKey('jump-$i')),
        ],
        const Text(
          'demo_pause / demo_resume stop and go; demo_timescale 1 is '
          'normal speed again.',
        ),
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
            ],
          ),
          if (_picked[i] case final k?) _verdict(q, k),
        ],
      ],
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
