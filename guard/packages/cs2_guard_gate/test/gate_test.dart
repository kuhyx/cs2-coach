import 'dart:async';

import 'package:cs2_guard_gate/src/gate_program.dart';
import 'package:design_system/testing.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gatelock_window/gatelock_window.dart';
import 'package:material_ui/material_ui.dart';

import 'support.dart';

void main() {
  late Rules rules;
  late FakeScreen screen;
  late List<int> codes;

  setUp(() {
    rules = Rules();
    screen = FakeScreen();
    codes = [];
  });

  Future<void> start(
    WidgetTester tester,
    Map<String, Object?> state, {
    bool isDemo = false,
    bool isStrip = false,
  }) async {
    Widget? shown;
    final program = GateProgram(
      rules.brain,
      isDemo: isDemo,
      screen: screen,
      vt: quietVt(),
      runtimeDir: ownFolder(),
      waitTurn: (_) async => null,
    );
    void show(GateWindow opened, Widget app) {
      rules.onGone = () => unawaited(opened.close());
      shown = app;
    }

    final run = isStrip ? program.strip : program.lock;
    unawaited(run(show).then(codes.add));
    await rules.show(tester, state);
    await tester.pumpWidget(shown!);
    await settle(tester);
  }

  Future<void> end(WidgetTester tester) async {
    await rules.close(tester);
    for (var i = 0; i < 40 && codes.isEmpty; i++) {
      await settle(tester);
    }
    expect(codes, [0]);
    expect(rules.events.last, 'closed');
  }

  for (final (width, height) in [(1366, 768), (2560, 1440)]) {
    testWidgets('the lock on $width x $height holds WCAG AAA', (tester) async {
      sized(tester, width.toDouble(), height.toDouble());
      screen.on = [monitorOf(width, height)];
      await start(tester, kLockState);
      expect(rules.events.take(2), ['up', 'shown']);
      expect(find.text('Ranked: 0 / 60 min'), findsOneWidget);
      expect(find.text('Close'), findsNothing);
      await expectWcagAaa(tester);
      await end(tester);
    });
  }

  testWidgets('a drill is pressed by mouse and by keyboard', (tester) async {
    sized(tester, 1366, 768);
    await start(tester, kLockState);
    await tester.tap(find.text('Spray the first ten bullets'));
    expect(rules.heard.last, {'event': 'press', 'id': 'spray'});
    await tester.sendKeyEvent(LogicalKeyboardKey.enter);
    expect(rules.heard.last, {'event': 'press', 'id': 'strafe'});
    await tester.sendKeyEvent(LogicalKeyboardKey.escape);
    expect(rules.events.last, 'press');
    await end(tester);
  });

  testWidgets('many drills are all on a small monitor', (tester) async {
    sized(tester, 1366, 768);
    final many = {
      ...kLockState,
      'rows': [
        for (var i = 0; i < 6; i++) ['d$i', 'Drill $i', '10 min'],
        ['match', 'Ranked', ''],
      ],
    };
    await start(tester, many);
    final bottom = tester.getBottomLeft(find.textContaining('timed out')).dy;
    expect(bottom, lessThan(768));
    await end(tester);
  });

  testWidgets('only the demo has a way out', (tester) async {
    sized(tester, 1366, 768);
    await start(tester, kLockState, isDemo: true);
    await expectWcagAaa(tester);
    await tester.tap(find.text('Close'));
    await tester.sendKeyEvent(LogicalKeyboardKey.escape);
    expect(rules.events, ['up', 'shown', 'close', 'close']);
    await end(tester);
  });

  testWidgets('the strip is beside CS2, and goes when told', (tester) async {
    sized(tester, 420, 160);
    screen.on = [monitorOf(1920, 1080), monitorOf(1920, 1080, left: 1920)];
    await start(tester, kStripState, isStrip: true);
    expect(rules.events, ['shown']);
    expect(screen.corners.last!.left, greaterThanOrEqualTo(1920));
    expect(find.text('CS2 · Strafe'), findsOneWidget);
    await expectWcagAaa(tester);
    await rules.show(tester, {...kStripState, 'shown': false});
    await tester.pump(const Duration(seconds: 1));
    expect(screen.corners.last, isNull);
    await end(tester);
  });

  testWidgets('a window that is not wanted any more never comes', (
    tester,
  ) async {
    await rules.close(tester);
    final program = GateProgram(rules.brain, isDemo: false, screen: screen);
    void never(GateWindow _, Widget _) => fail('it came');
    expect(await program.lock(never), 0);
    expect(await program.strip(never), 0);
  });
}
