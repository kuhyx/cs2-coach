/// `cs2_guard_gate lock|strip [--demo]`: one window of cs2-guard. Only
/// `cs2_guard/_flutter.py` starts it, which has the rules and says what to show.
library;

import 'dart:async';
import 'dart:io';

import 'package:cs2_guard_gate/src/gate_program.dart';
import 'package:gatelock_window/gatelock_window.dart';

void main(List<String> arguments) {
  final errors = ErrorReporter(app: 'cs2-guard', repo: 'kuhyx/cs2-coach');
  runLock(errors, (run) {
    final brain = Brain(
      stdin,
      write: stdout.writeln,
      onGone: () => unawaited(run.window?.close()),
      warn: warnOnStderr,
    );
    final program = GateProgram(
      brain,
      isDemo: arguments.contains('--demo'),
      screen: GtkXScreen(),
    );
    return arguments.firstOrNull == 'strip'
        ? program.strip(run.show)
        : program.lock(run.show);
  });
}
