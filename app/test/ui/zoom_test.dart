// kuhy, 2026-12-19: "can we make the desktop screen scalable to my 4k
// screen ... now obviously on phone it should be adaptable".
import 'package:cs2_coach/ui/zoom.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

const _probe = ValueKey('probe');
final _fitted = find.descendant(
  of: find.byType(AppZoom),
  matching: find.byType(FittedBox),
);
final _linux = TargetPlatformVariant.only(TargetPlatform.linux);

Future<void> _app(WidgetTester tester, Size window) async {
  tester.view
    ..physicalSize = window
    ..devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    const MaterialApp(
      home: Scaffold(
        body: SizedBox.expand(
          child: AppZoom(child: SizedBox.expand(key: _probe)),
        ),
      ),
    ),
  );
  await tester.pumpAndSettle();
}

Size _laid(WidgetTester tester) => tester.getSize(find.byKey(_probe));

double _drawn(WidgetTester tester) =>
    tester.getSize(_fitted).width / _laid(tester).width;

Future<void> _ctrl(WidgetTester tester, LogicalKeyboardKey k) async {
  await tester.sendKeyDownEvent(LogicalKeyboardKey.controlLeft);
  await tester.sendKeyEvent(k);
  await tester.sendKeyUpEvent(LogicalKeyboardKey.controlLeft);
  await tester.pumpAndSettle();
}

/// Ctrl and [k] sent as raw events, for keys the test keyboard lacks.
Future<void> _raw(
  WidgetTester tester,
  LogicalKeyboardKey k,
  PhysicalKeyboardKey p,
) async {
  await tester.sendKeyDownEvent(LogicalKeyboardKey.controlLeft);
  HardwareKeyboard.instance.handleKeyEvent(
    KeyDownEvent(physicalKey: p, logicalKey: k, timeStamp: Duration.zero),
  );
  HardwareKeyboard.instance.handleKeyEvent(
    KeyUpEvent(physicalKey: p, logicalKey: k, timeStamp: Duration.zero),
  );
  await tester.sendKeyUpEvent(LogicalKeyboardKey.controlLeft);
  await tester.pumpAndSettle();
}

void main() {
  setUp(() => SharedPreferences.setMockInitialValues({}));

  test('autoZoom: 1x up to the base window, the tighter side past it', () {
    expect(autoZoom(const Size(800, 600)), 1);
    expect(autoZoom(const Size(3840, 2160)), closeTo(2.4, 0.01));
    expect(autoZoom(const Size(3840, 900)), 1);
    expect(autoZoom(const Size(10000, 8000)), 3);
  });

  testWidgets('the phone is never scaled', (tester) async {
    await _app(tester, const Size(3840, 2160));
    expect(_fitted, findsNothing);
    expect(_laid(tester), const Size(3840, 2160));
  });

  group('desktop', () {
    testWidgets('a small window is laid out as it is', (tester) async {
      await _app(tester, const Size(1200, 800));
      expect(_fitted, findsNothing);
      expect(desktop, isTrue);
    }, variant: _linux);

    testWidgets('4K: laid out smaller and drawn 2.4 times as big', (
      tester,
    ) async {
      await _app(tester, const Size(3840, 2160));
      expect(_laid(tester).width, closeTo(3840 / 2.4, 1));
      expect(_drawn(tester), closeTo(2.4, 0.01));
      final ctx = tester.element(find.byKey(_probe));
      expect(MediaQuery.sizeOf(ctx).width, closeTo(3840 / 2.4, 1));
      expect(MediaQuery.devicePixelRatioOf(ctx), closeTo(2.4, 0.01));
    }, variant: _linux);

    testWidgets('Ctrl +, Ctrl -, Ctrl 0 change it and it is kept', (
      tester,
    ) async {
      await _app(tester, const Size(2880, 1800));
      expect(_drawn(tester), closeTo(2, 0.01));
      await _ctrl(tester, LogicalKeyboardKey.equal);
      expect(_drawn(tester), closeTo(2.2, 0.01));
      final prefs = await SharedPreferences.getInstance();
      expect(prefs.getDouble('ui_zoom'), 1.1);
      await _ctrl(tester, LogicalKeyboardKey.minus);
      await _ctrl(tester, LogicalKeyboardKey.minus);
      expect(_drawn(tester), closeTo(1.8, 0.01));
      await _ctrl(tester, LogicalKeyboardKey.digit0);
      expect(_drawn(tester), closeTo(2, 0.01));
      // other keys, and + without Ctrl, are left to the app
      await _ctrl(tester, LogicalKeyboardKey.keyA);
      await tester.sendKeyEvent(LogicalKeyboardKey.equal);
      await tester.pumpAndSettle();
      expect(_drawn(tester), closeTo(2, 0.01));
    }, variant: _linux);

    testWidgets('Ctrl + shows its percent; + , the numpad and a held key', (
      tester,
    ) async {
      await _app(tester, const Size(2880, 1800));
      // Ctrl Shift = types a +, which the test keyboard cannot send
      await _raw(tester, LogicalKeyboardKey.add, PhysicalKeyboardKey.equal);
      expect(find.text('Zoom 110 %'), findsOneWidget);
      await _ctrl(tester, LogicalKeyboardKey.numpadAdd);
      expect(find.text('Zoom 120 %'), findsOneWidget);
      expect(find.text('Zoom 110 %'), findsNothing);
      expect(_drawn(tester), closeTo(2.4, 0.01));
      await _raw(
        tester,
        LogicalKeyboardKey.numpadSubtract,
        PhysicalKeyboardKey.numpadSubtract,
      );
      expect(find.text('Zoom 110 %'), findsOneWidget);
      await tester.sendKeyDownEvent(LogicalKeyboardKey.controlLeft);
      await tester.sendKeyDownEvent(LogicalKeyboardKey.minus);
      await tester.sendKeyRepeatEvent(LogicalKeyboardKey.minus);
      await tester.sendKeyUpEvent(LogicalKeyboardKey.minus);
      await tester.sendKeyUpEvent(LogicalKeyboardKey.controlLeft);
      await tester.pumpAndSettle();
      expect(find.text('Zoom 90 %'), findsOneWidget);
      await _ctrl(tester, LogicalKeyboardKey.numpad0);
      expect(find.text('Zoom 100 %'), findsOneWidget);
      expect(_drawn(tester), closeTo(2, 0.01));
    }, variant: _linux);

    testWidgets('Ctrl + and Ctrl - stop at the bounds', (tester) async {
      await _app(tester, const Size(2880, 1800));
      for (var i = 0; i < 15; i++) {
        await _ctrl(tester, LogicalKeyboardKey.equal);
      }
      expect(find.text('Zoom 200 %'), findsOneWidget);
      expect(_drawn(tester), closeTo(4, 0.01));
      for (var i = 0; i < 20; i++) {
        await _ctrl(tester, LogicalKeyboardKey.minus);
      }
      expect(find.text('Zoom 50 %'), findsOneWidget);
      final prefs = await SharedPreferences.getInstance();
      expect(prefs.getDouble('ui_zoom'), minZoom);
    }, variant: _linux);

    testWidgets('down to 1x: not scaled at all', (tester) async {
      SharedPreferences.setMockInitialValues({'ui_zoom': 0.5});
      await _app(tester, const Size(2880, 1800));
      expect(_fitted, findsNothing);
    }, variant: _linux);

    testWidgets('a kept zoom applies at start, within bounds', (tester) async {
      SharedPreferences.setMockInitialValues({'ui_zoom': 9.0});
      await _app(tester, const Size(1440, 900));
      expect(_drawn(tester), closeTo(maxZoom, 0.01));
    }, variant: _linux);
  });
}
