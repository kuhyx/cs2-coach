/// A drill's changes since he last played it, rated in the app (kuhy,
/// 2026-12-20: "I should then rate those changes 'neutral' and 'thumbs up'
/// should be KEPT, negative one + my negative feedback should be reverted
/// IMMEDIATELY right inside the tutor itself"). The coach reverts a down at
/// once and tells every later review what he rejected.
library;

import 'package:cs2_coach/data/changes.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/ui/common.dart';
import 'package:cs2_coach/ui/fit.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// "N new" on a drill's row: opens its changes; nothing when there are none.
class ChangesButton extends StatelessWidget {
  /// The button for drill [id] named [name] over [store]'s changes.
  const new(this.store, this.id, this.name, {super.key});

  /// The coach.
  final CoachStore store;

  /// The drill's id.
  final String id;

  /// The drill's name.
  final String name;

  @override
  Widget build(BuildContext context) {
    final ch = store.changes[id];
    final busy = ch?.items.any((i) => i.down && i.state != 'live') ?? false;
    if (ch == null || (ch.open == 0 && !busy)) return const SizedBox.shrink();
    return TextButton(
      key: ValueKey('changes-$id'),
      onPressed: () => showSheet(context, '$name · since ${ch.since}', [
        Flexible(
          child: SingleChildScrollView(
            child: ListenableBuilder(
              listenable: store,
              builder: (context, _) => Column(
                children: [
                  for (final it in store.changes[id]?.items ?? <ChangeItem>[])
                    _row(context, it),
                ],
              ),
            ),
          ),
        ),
      ]),
      child: Text(ch.open > 0 ? '${ch.open} new' : 'changes'),
    );
  }

  Widget _row(BuildContext context, ChangeItem it) => ListTile(
    key: ValueKey('change-${it.sha}'),
    contentPadding: EdgeInsets.zero,
    title: Text(it.title),
    subtitle: Text(it.date),
    onTap: () => _body(context, it),
    trailing: it.down
        ? Text(it.revert)
        : Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              _rate(context, it, 'neutral', Icons.remove, 'Neutral'),
              _rate(context, it, 'up', Icons.thumb_up, 'Keep', AppDemo.done),
              _rate(
                context,
                it,
                'down',
                Icons.thumb_down,
                'Revert',
                AppDemo.undo,
              ),
            ],
          ),
  );

  Widget _rate(
    BuildContext context,
    ChangeItem it,
    String rating,
    IconData icon,
    String tip, [
    AppDemo? demo,
  ]) => AppTip(
    word: tip,
    demo: demo,
    child: IconButton(
      key: ValueKey('rate-$rating-${it.sha}'),
      icon: Icon(icon),
      onPressed: () async {
        final note = rating == 'down' ? await _why(context, it) : '';
        if (note == null || !context.mounted) return;
        await runAction(
          context,
          () => store.act('change_rating', {
            'sha': it.sha,
            'rating': rating,
            'note': note,
          }),
          done: rating == 'down' ? 'Reverting…' : 'Kept',
        );
      },
    ),
  );

  Future<void> _body(BuildContext context, ChangeItem it) => showDialog<void>(
    context: context,
    builder: (context) => AlertDialog(
      title: Text(it.title),
      content: SingleChildScrollView(
        child: FutureBuilder<String>(
          future: store.changeBody(it.sha),
          builder: (context, snap) => Text(
            snap.hasError ? 'Failed: ${snap.error}' : snap.data ?? 'Loading…',
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('Close'),
        ),
      ],
    ),
  );

  /// His words on a down; null when cancelled.
  Future<String?> _why(BuildContext context, ChangeItem it) {
    final field = TextEditingController();
    return showDialog<String>(
      context: context,
      builder: (context) => AlertDialog(
        icon: const Icon(Icons.undo),
        title: const Text('Revert'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(it.title),
            TextField(
              key: const ValueKey('why'),
              controller: field,
              autofocus: true,
              maxLines: 3,
              decoration: const InputDecoration(labelText: 'Why?'),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Cancel'),
          ),
          ListenableBuilder(
            listenable: field,
            builder: (context, _) => FilledButton(
              key: const ValueKey('revert'),
              onPressed: field.text.trim().isEmpty
                  ? null
                  : () => Navigator.pop(context, field.text.trim()),
              child: const Text('Revert'),
            ),
          ),
        ],
      ),
    );
  }
}
