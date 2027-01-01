/// The coach's health in a dialog: CS2's install, the background services,
/// the demos and the last lock release (the web GUI's top bar badges).
library;

import 'package:cs2_coach/data/health.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// The app bar's health button: a check when all is well, else a warning
/// with how many things are wrong; null while the health is unknown.
Widget? healthButton(BuildContext context, CoachStore store) {
  final h = store.coachHealth;
  if (h == null) return null;
  final bad = h.problems;
  return MergeSemantics(
    child: AppTip(
      word: 'Health',
      demo: AppDemo.open,
      child: IconButton(
        key: const ValueKey('health'),
        icon: bad == 0
            ? Icon(
                Icons.check_circle_outline,
                color: context.statusColors.success,
              )
            : Badge(
                label: Text('$bad'),
                child: Icon(
                  Icons.warning_amber,
                  color: context.statusColors.warning,
                ),
              ),
        onPressed: () => showDialog<void>(
          context: context,
          builder: (context) => HealthDialog(h),
        ),
      ),
    ),
  );
}

/// Lists [health].
class HealthDialog extends StatelessWidget {
  /// A dialog of [health].
  const new(this.health, {super.key});

  /// What it shows.
  final Health health;

  @override
  Widget build(BuildContext context) {
    final h = health;
    Widget row(bool ok, String title, String value) => ListTile(
      leading: Icon(
        ok ? Icons.check_circle : Icons.error,
        color: ok ? context.statusColors.success : context.statusColors.danger,
      ),
      title: Text(title),
      trailing: Text(value),
    );
    return AlertDialog(
      title: const Text('Health'),
      content: SizedBox(
        width: 420,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            row(
              h.cs2Ready,
              'CS2',
              h.cs2Ready
                  ? 'ready'
                  : h.cs2Present
                  ? '${h.cs2Pct.round()} % downloaded'
                  : 'missing',
            ),
            for (final MapEntry(key: unit, value: name) in serviceNames.entries)
              row(
                h.units[unit] == true,
                name,
                h.units[unit] == true ? 'on' : 'off',
              ),
            row(true, 'Demos', '${h.demos}'),
            if (h.lastRelease case final text?)
              ListTile(
                leading: Icon(
                  Icons.lock_open,
                  color: h.releaseActive ? context.statusColors.warning : null,
                ),
                title: Text(h.releaseActive ? 'Released' : 'Release'),
                subtitle: Text(text),
              ),
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('Close'),
        ),
      ],
    );
  }
}
