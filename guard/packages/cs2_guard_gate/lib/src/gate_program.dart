/// From the start of a window to its exit code.
library;

import 'dart:io';

import 'package:cs2_guard_gate/src/lock_screen.dart';
import 'package:cs2_guard_gate/src/told.dart';
import 'package:flutter/widgets.dart';
import 'package:gatelock_window/gatelock_window.dart';

/// The same as `APP` and `RANK_CS2_GUARD` in Python: there is one claim.
const kName = 'cs2_guard';

/// The last of the locks in the morning.
const kRank = 120;

/// Draws a window.
typedef Show = void Function(GateWindow window, Widget app);

/// The first monitor that [game] does not cover, a second one before the main
/// one: the game starts on that, also when its window is not up yet.
Monitor? freeMonitor(List<Monitor> monitors, Area? game) {
  bool isFree(Monitor one) {
    if (game == null) return true;
    final area = one.area;
    return area.left >= game.left + game.width ||
        game.left >= area.left + area.width ||
        area.top >= game.top + game.height ||
        game.top >= area.top + area.height;
  }

  for (final isMain in [false, true]) {
    for (final one in monitors) {
      if (one.primary == isMain && isFree(one)) return one;
    }
  }
  return null;
}

/// One run of the program.
class GateProgram {
  /// A window that shows what [brain] says.
  new(
    this.brain, {
    required this.isDemo,
    required this.screen,
    this.vt,
    this.runtimeDir,
    this.waitTurn = waitForTurn,
  });

  /// The rules.
  final Brain brain;

  /// Whether it takes nothing from other programs, and has a way out.
  final bool isDemo;

  /// The X server.
  final XScreen screen;

  /// The consoles; null for the real ones.
  final VtSwitch? vt;

  /// The folder of the claims; null for the real one.
  final Directory? runtimeDir;

  /// Waits behind the stronger locks.
  final TakeTurn waitTurn;

  GateWindow _window({VoidCallback? onShown}) {
    final policy = GrabPolicy(
      kind: isDemo ? GrabKind.local : GrabKind.global,
      disableVt: !isDemo,
    );
    return GateWindow(
      screen: screen,
      arbiter: Arbiter(
        kName,
        kRank,
        grab: policy.kind.name,
        disableVt: policy.disableVt,
        runtimeDir: runtimeDir,
      ),
      vt: vt,
      policy: policy,
      takeTurn: waitTurn,
      onShown: onShown,
      stripOn: (monitors) =>
          brain.flag('shown') ? freeMonitor(monitors, brain.game) : null,
    );
  }

  /// Locks until the rules are done with it. [show] draws the window.
  Future<int> lock(Show show) async {
    await brain.ready;
    if (brain.gone) return 0;
    // It runs, and may now wait long for its turn.
    brain.say('up');
    final window = _window(onShown: () => brain.say('shown'));
    show(
      window,
      GateApp(
        window: window,
        surface: (context, at) =>
            LockScreen(brain: brain, window: window, at: at, isDemo: isDemo),
      ),
    );
    await window.open();
    await window.closed;
    brain.say('closed');
    return 0;
  }

  /// Shows the strip while the rules want one. It never takes a turn among the
  /// locks: the game has the screen.
  Future<int> strip(Show show) async {
    await brain.ready;
    if (brain.gone) return 0;
    final window = _window();
    show(
      window,
      GateApp(window: window, surface: (_, _) => const SizedBox.shrink()),
    );
    window.showStrip(
      () => StripContent(brain.text('title'), brain.words('lines')),
    );
    brain.say('shown');
    await window.closed;
    brain.say('closed');
    return 0;
  }
}
