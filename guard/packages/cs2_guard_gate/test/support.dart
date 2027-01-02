/// The windows without a screen and without the rules in Python.
library;

import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:ui';

import 'package:flutter_test/flutter_test.dart';
import 'package:gatelock_window/gatelock_window.dart';

/// A monitor of this size at [left].
Monitor monitorOf(int width, int height, {int left = 0}) => (
  name: '$width+$left',
  area: (left: left, top: 0, width: width, height: height),
  primary: left == 0,
);

/// Says yes to all.
class FakeScreen implements XScreen {
  /// The monitors.
  List<Monitor> on = [monitorOf(1366, 768)];

  /// Where the strip was, in order; null each time it went.
  final List<Area?> corners = [];

  @override
  List<Monitor>? monitors() => on;

  @override
  void cover({required bool raise}) {}

  @override
  void raise() {}

  @override
  bool grab() => true;

  @override
  void ungrab() {}

  @override
  void focus() {}

  @override
  List<String> raisePrompts() => const [];

  @override
  void corner(Area area) => corners.add(area);

  @override
  void hide() => corners.add(null);
}

/// The consoles, which nobody touches.
VtSwitch quietVt() => VtSwitch(
  run: (program, args) async => 'options:       srvrkeys:none\n',
  devices: () => 'keyboard',
  warn: (_) {},
);

/// A day with two drills left and a coach that said no.
const Map<String, Object?> kLockState = {
  'title': 'CS2 practice · Drill week',
  'minutes': ['25 / 130 min  (+12 banked)', 'Ranked: 0 / 60 min'],
  'fraction': 0.2,
  'rows': [
    ['strafe', 'Counter-strafe on the recoil map, both sides', '10 min'],
    ['spray', 'Spray the first ten bullets', '15 min'],
    ['match', 'Ranked', ''],
  ],
  'main': 'strafe',
  'status': 'Coach: timed out after 20 s',
  'error': true,
};

/// The strip while CS2 loads on the main monitor.
const Map<String, Object?> kStripState = {
  'shown': true,
  'title': 'CS2 · Strafe',
  'lines': ['25/130 min today', '⏳ Loading → 🔒', 'active 0/10 min'],
  'cs2': [0, 0, 1920, 1080],
};

/// The other end of the window.
class Rules {
  /// Opens the line.
  new() {
    addTearDown(_input.close);
  }

  final StreamController<List<int>> _input = StreamController();

  /// What the window said.
  final List<Map<String, Object?>> heard = [];

  /// Whether the window was told to go.
  int gone = 0;

  /// Runs when the window has to go.
  void Function()? onGone;

  /// The end in the window.
  late final Brain brain = Brain(
    _input.stream,
    write: (line) => heard.add(jsonDecode(line) as Map<String, Object?>),
    onGone: () {
      gone++;
      onGone?.call();
    },
    warn: (message) => throw StateError(message),
  );

  /// The names of what it heard.
  List<Object?> get events => [for (final one in heard) one['event']];

  /// Shows [state].
  Future<void> show(WidgetTester tester, Map<String, Object?> state) =>
      _say(tester, {'state': state});

  /// Ends the window.
  Future<void> close(WidgetTester tester) => _say(tester, {'close': true});

  Future<void> _say(WidgetTester tester, Map<String, Object?> what) async {
    // Made at its first use: it must listen by now.
    unawaited(brain.ready);
    _input.add(utf8.encode('${jsonEncode(what)}\n'));
    await settle(tester);
  }
}

/// Lets files and programs answer, then draws.
Future<void> settle(WidgetTester tester) async {
  for (var i = 0; i < 5; i++) {
    await tester.runAsync(
      () => Future<void>.delayed(const Duration(milliseconds: 10)),
    );
    await tester.pump(const Duration(milliseconds: 20));
  }
}

/// A folder for the claims of one test.
Directory ownFolder() {
  final folder = Directory.systemTemp.createTempSync('cs2_gate');
  addTearDown(() => folder.deleteSync(recursive: true));
  return folder;
}

/// Gives the test a window of this size.
void sized(WidgetTester tester, double width, double height) {
  tester.view
    ..physicalSize = Size(width, height)
    ..devicePixelRatio = 1;
  addTearDown(tester.view.reset);
}
