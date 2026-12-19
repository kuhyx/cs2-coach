/// The open desktop window follows a new build on its own (kuhy, 2026-12-19:
/// "it should work even if it keeps opened, if you change something it should
/// automatically adapt to it without need of me to restart it").
///
/// run.sh installs a build into its own app.d/ folder and points app-current
/// at it (scripts/app_builds.sh). The running window checks that link; once it
/// names another build, it starts that build and quits, so the window comes
/// back on the new code by itself.
library;

import 'dart:async';
import 'dart:io';

/// How often the link is checked.
const selfUpdatePeriod = Duration(seconds: 5);

/// app-current's executable under [env]'s data home (scripts/app_builds.sh).
String installedPath(Map<String, String> env) =>
    '${env['XDG_DATA_HOME'] ?? '${env['HOME']}/.local/share'}'
    '/cs2-coach/app-current/cs2_coach';

/// Starts [exe] on its own, outliving this process.
Future<Object?> startDetached(String exe) =>
    Process.start(exe, const [], mode: ProcessStartMode.detached);

/// What [SelfUpdate] needs from the system (fakes in tests).
class SelfUpdateIo {
  /// See the fields.
  const new({
    required this.running,
    required this.installed,
    required this.start,
    required this.quit,
  });

  /// The system's: this process's executable, app-current's target, a
  /// detached start and exit.
  factory system() => SelfUpdateIo(
    running: () => File(Platform.resolvedExecutable).resolveSymbolicLinksSync(),
    installed: () =>
        File(installedPath(Platform.environment)).resolveSymbolicLinksSync(),
    start: startDetached,
    quit: () => exit(0), // coverage:ignore-line
  );

  /// The real path of the running executable.
  final String Function() running;

  /// The real path of the installed build's executable (throws when none).
  final String Function() installed;

  /// Starts [exe] detached.
  final Future<Object?> Function(String exe) start;

  /// Ends this process.
  final void Function() quit;
}

/// Watches app-current and hands the window to a newer build.
class SelfUpdate {
  /// A watcher over [io]; [check] it, or [begin] the periodic checks.
  new(this.io);

  /// The system access.
  final SelfUpdateIo io;
  bool _moving = false;

  /// Starts the periodic checks (Linux desktop only, not a dev run).
  Timer? begin() {
    final String mine;
    try {
      mine = io.running();
      io.installed();
    } on FileSystemException {
      return null; // not an installed build (flutter run, the phone)
    }
    if (!mine.contains('/cs2-coach/app')) return null;
    return Timer.periodic(selfUpdatePeriod, (_) => unawaited(check()));
  }

  /// Once: a build other than this one is installed: start it and quit.
  Future<bool> check() async {
    if (_moving) return false;
    final String next;
    try {
      next = io.installed();
    } on FileSystemException {
      return false; // mid-install or pruned: the next check sees it
    }
    if (next == io.running()) return false;
    _moving = true;
    try {
      await io.start(next);
    } on ProcessException {
      _moving = false;
      return false;
    }
    io.quit();
    return true;
  }
}
