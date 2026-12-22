/// Today's card for the spray rung asked however a verified session ended
/// (the coach's coach/rmask.py): his pick goes to the gun's ladder pointer
/// before the drill starts again.
library;

import 'package:cs2_coach/data/rung_ask.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/ui/common.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// "Highest rung cleared?", its rungs to pick from and Save.
class RungAskCard extends StatefulWidget {
  /// The card for [ask] from [store].
  const new(this.store, this.ask, {super.key});

  /// The coach.
  final CoachStore store;

  /// The question.
  final RungAsk ask;

  @override
  State<RungAskCard> createState() => _RungAskState();
}

class _RungAskState extends State<RungAskCard> {
  late int _value = widget.ask.initial;

  @override
  void didUpdateWidget(RungAskCard old) {
    super.didUpdateWidget(old);
    if (old.ask.initial != widget.ask.initial) _value = widget.ask.initial;
  }

  @override
  Widget build(BuildContext context) {
    final ask = widget.ask;
    return Section(
      ask.question,
      children: [
        Text(
          'Your ${ask.gun} spray session of ${ask.date} '
          '(${fmt(ask.minutes, 0)} min) ended ${ask.why} with no rung saved.',
        ),
        const SizedBox(height: AppSpacing.sm),
        Row(
          children: [
            Expanded(
              child: DropdownButton<int>(
                key: const ValueKey('rung-ask'),
                isExpanded: true,
                value: _value,
                items: [
                  for (final c in ask.choices)
                    DropdownMenuItem(
                      value: c.value,
                      child: Text(c.label, overflow: TextOverflow.ellipsis),
                    ),
                ],
                onChanged: (v) => setState(() => _value = v ?? _value),
              ),
            ),
            const SizedBox(width: AppSpacing.sm),
            FilledButton(
              key: const ValueKey('rung-save'),
              onPressed: () => runAction(
                context,
                () => widget.store.act('spray_rung', {'value': _value}),
                done: 'Rung saved',
              ),
              child: const Text('Save'),
            ),
          ],
        ),
      ],
    );
  }
}
