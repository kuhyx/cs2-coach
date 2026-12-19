import 'package:cs2_coach/screens/review_clock.dart';
import 'package:flutter/gestures.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  test('only active seconds count: input in the last minute or playing', () {
    final c = ReviewClock();
    addTearDown(c.dispose);
    for (var i = 0; i < 90; i++) {
      c.tick(visible: true, playing: false);
    }
    expect(c.seconds, 0);
    c.input();
    for (var i = 0; i < 90; i++) {
      c.tick(visible: true, playing: false);
    }
    expect(c.seconds, activeAfterInput);
    c
      ..tick(visible: true, playing: true)
      ..tick(visible: false, playing: true);
    expect((c.seconds, c.minutes), (61, 1));
  });

  testWidgets('a hover, a move or a scroll is input too', (tester) async {
    final c = ReviewClock();
    addTearDown(c.dispose);
    await tester.pumpWidget(
      MaterialApp(
        home: ActiveTime(
          clock: c,
          playing: () => false,
          child: const SizedBox.expand(),
        ),
      ),
    );
    final mouse = await tester.createGesture(kind: PointerDeviceKind.mouse);
    await mouse.addPointer(location: const Offset(5, 5));
    addTearDown(mouse.removePointer);
    for (var i = 0; i < 3; i++) {
      await tester.pump(const Duration(seconds: 59));
      await mouse.moveTo(Offset(10.0 + i, 10));
    }
    await tester.sendEventToBinding(
      const PointerScrollEvent(
        position: Offset(10, 10),
        scrollDelta: Offset(0, 20),
      ),
    );
    await tester.pump(const Duration(seconds: 59));
    await tester.dragFrom(const Offset(20, 20), const Offset(0, 40));
    await tester.pump(const Duration(seconds: 59));
    expect(c.seconds, greaterThanOrEqualTo(5 * 59 - 2));
    await tester.pumpWidget(const SizedBox());
  });
}
