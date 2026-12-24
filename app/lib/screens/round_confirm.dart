/// The one question a round of a kind he already reads right asks first
/// (coach/roundrepeat.py; plan R2: his 5 "moving" rounds all said "should
/// have stopped" and took 36-44 s each): "Same as round X?", with what he
/// wrote then and Claude's read of it. Yes saves the review at once, No
/// opens the whole guide.
library;

import 'package:cs2_coach/data/round_guide.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// "Same as round X?" with Yes and No.
class RoundConfirm extends StatelessWidget {
  /// Asks [confirm]; [onAnswer] gets true for Yes.
  const new({required this.confirm, required this.onAnswer, super.key});

  /// The question and the earlier review it points at.
  final GuideConfirm confirm;

  /// His answer: true, the same; false, the whole guide.
  final ValueChanged<bool> onAnswer;

  @override
  Widget build(BuildContext context) {
    final c = confirm;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(c.q, style: Theme.of(context).textTheme.titleSmall),
        if (c.earlier.isNotEmpty) Text('You wrote then: ${c.earlier}'),
        if (c.read.isNotEmpty)
          Text(
            'Claude: ${c.read}',
            style: TextStyle(
              color: Theme.of(context).colorScheme.onSurfaceVariant,
            ),
          ),
        const SizedBox(height: AppSpacing.sm),
        Wrap(
          spacing: AppSpacing.sm,
          children: [
            FilledButton(
              key: const ValueKey('confirm-yes'),
              onPressed: () => onAnswer(true),
              child: const Text('Yes: the same, save it'),
            ),
            OutlinedButton(
              key: const ValueKey('confirm-no'),
              onPressed: () => onAnswer(false),
              child: const Text('No: the whole guide'),
            ),
          ],
        ),
      ],
    );
  }
}
