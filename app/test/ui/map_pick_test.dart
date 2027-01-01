import 'package:cs2_coach/ui/map_pick.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/harness.dart';

void main() {
  testWidgets('a tap and the keys pick a point', (tester) async {
    final picked = <Offset>[];
    await tester.pumpWidget(
      host(
        Center(
          child: SizedBox.square(
            dimension: 200,
            child: MapPick(
              onPick: picked.add,
              child: const ColoredBox(color: Colors.black),
            ),
          ),
        ),
        themed: true,
      ),
    );
    await tester.tap(find.byType(MapPick));
    expect(picked.single, const Offset(100, 100));

    Future<void> press(LogicalKeyboardKey key) async {
      await tester.sendKeyEvent(key);
      await tester.pump();
    }

    await press(LogicalKeyboardKey.tab);
    await press(LogicalKeyboardKey.arrowRight);
    await press(LogicalKeyboardKey.arrowUp);
    await press(LogicalKeyboardKey.enter);
    expect(picked.last, const Offset(105, 95));

    // Shift: small steps; a key that is not ours does nothing
    await tester.sendKeyDownEvent(LogicalKeyboardKey.shiftLeft);
    await press(LogicalKeyboardKey.arrowLeft);
    await press(LogicalKeyboardKey.arrowDown);
    await tester.sendKeyUpEvent(LogicalKeyboardKey.shiftLeft);
    await press(LogicalKeyboardKey.keyA);
    await press(LogicalKeyboardKey.space);
    expect(picked.last, const Offset(104, 96));
    expect(picked, hasLength(3));
  });
}
