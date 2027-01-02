/// The lock on one monitor: the minutes of the day, the drills, the last word.
library;

import 'package:cs2_guard_gate/src/told.dart';
import 'package:design_system/design_system.dart';
import 'package:flutter/services.dart';
import 'package:gatelock_window/gatelock_window.dart';
import 'package:kuhy_credit/kuhy_credit.dart';
import 'package:material_ui/material_ui.dart';

const Color _text = AppPalette.textOnDark;
const Color _muted = AppPalette.mutedOnDark;

/// How wide the column is.
const double _width = 640;

/// All that one monitor shows.
class LockScreen extends StatelessWidget {
  /// Draws what [brain] says on the monitor [at].
  const new({
    required this.brain,
    required this.window,
    required this.at,
    required this.isDemo,
    super.key,
  });

  /// The rules.
  final Brain brain;

  /// The lock.
  final GateWindow window;

  /// The monitor.
  final GateSurface at;

  /// Whether there is a way out.
  final bool isDemo;

  void _close() => brain.say('close');

  Widget _drill(List<String> row, GateTheme theme) {
    final [id, name, extra] = row;
    final isMain = id == brain.text('main');
    void press() => brain.say('press', {'id': id});
    const icon = Icon(Icons.play_arrow);
    // The name is in the button: a screen reader needs no row around it.
    final label = Text(name);
    return Row(
      spacing: theme.md,
      children: [
        Flexible(
          child: isMain
              ? FilledButton.icon(
                  onPressed: press,
                  autofocus: at.first,
                  icon: icon,
                  label: label,
                )
              : OutlinedButton.icon(onPressed: press, icon: icon, label: label),
        ),
        if (extra.isNotEmpty) Text(extra, style: theme.body(_muted)),
      ],
    );
  }

  Widget _said(GateTheme theme) {
    final status = brain.text('status');
    final isError = brain.flag('error');
    return Semantics(
      liveRegion: true,
      child: Row(
        spacing: theme.sm,
        children: [
          if (isError && status.isNotEmpty)
            const Icon(
              Icons.warning_amber,
              color: AppPalette.danger,
              semanticLabel: 'Problem',
            ),
          Expanded(
            child: Text(
              status,
              style: theme.body(isError ? AppPalette.danger : _text),
            ),
          ),
        ],
      ),
    );
  }

  Widget _column(GateTheme theme) => Column(
    mainAxisSize: MainAxisSize.min,
    crossAxisAlignment: CrossAxisAlignment.start,
    spacing: theme.sm,
    children: [
      Semantics(
        header: true,
        child: Text(
          brain.text('title') + (window.failed ? '   ⚠' : ''),
          style: theme.title(_text, bold: true),
        ),
      ),
      for (final line in brain.words('minutes'))
        Text(line, style: theme.subtitle(_text)),
      LinearProgressIndicator(
        value: brain.part('fraction'),
        minHeight: theme.md,
        semanticsLabel: 'Minutes done today',
      ),
      SizedBox(height: theme.sm),
      for (final row in brain.drills) _drill(row, theme),
      SizedBox(height: theme.sm),
      Text(
        'Only time in the game counts. Alt-Tab brings the lock back.',
        style: theme.caption(_muted),
      ),
      _said(theme),
    ],
  );

  @override
  Widget build(BuildContext context) => CallbackShortcuts(
    bindings: {
      if (isDemo) const SingleActivator(LogicalKeyboardKey.escape): _close,
    },
    child: ListenableBuilder(
      listenable: Listenable.merge([brain, window]),
      builder: (context, _) {
        final theme = at.theme;
        return Padding(
          padding: EdgeInsets.all(theme.xl),
          child: Column(
            children: [
              Expanded(
                child: GateScroll(
                  center: true,
                  child: Center(
                    child: ConstrainedBox(
                      constraints: const BoxConstraints(maxWidth: _width),
                      child: _column(theme),
                    ),
                  ),
                ),
              ),
              Row(
                mainAxisAlignment: MainAxisAlignment.end,
                spacing: theme.md,
                children: [
                  if (isDemo)
                    OutlinedButton(
                      onPressed: _close,
                      child: const Text('Close'),
                    ),
                  const KuhyCredit(),
                ],
              ),
            ],
          ),
        );
      },
    ),
  );
}
