import 'package:cs2_coach/screens/progress_screen.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_coach.dart';
import '../support/fixtures.dart';
import '../support/harness.dart';

void main() {
  testWidgets('practice against its targets; sessions and ratings deleted', (
    tester,
  ) async {
    tester.view
      ..physicalSize = const Size(1000, 4000)
      ..devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final coach = FakeCoach();
    await pumpScreen(tester, coach, ProgressScreen.new);
    await tab(tester, 'Practice');
    expect(find.text('Moving 14 %'), findsOneWidget);
    expect(find.text('Counter-strafed 55 %'), findsOneWidget);
    expect(find.text('Stop to shot 120 ms'), findsOneWidget);
    expect(find.text('Shots 60'), findsOneWidget);
    expect(find.byIcon(Icons.cancel), findsNWidgets(2));

    await tab(tester, 'Rating');
    await tester.tap(find.text('1 logged').first);
    await tester.pumpAndSettle();
    expect(find.text('9100'), findsOneWidget);
    await tester.tap(find.byTooltip('Delete'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();
    expect(coach.posts, isEmpty);
    await tester.tap(find.byTooltip('Delete'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Delete'));
    await settle(tester);
    expect(lastPost(coach), [
      'delete',
      {'kind': 'rating', 'index': 0},
    ]);

    await tab(tester, 'Drills');
    await tester.tap(find.text('2 logged'));
    await tester.pumpAndSettle();
    expect(find.text('22 ✓ verified'), findsOneWidget);
    await tester.tap(find.byTooltip('Delete').last);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Delete'));
    await settle(tester);
    expect(lastPost(coach), [
      'delete',
      {'kind': 'session', 'index': 0},
    ]);
  });

  testWidgets('practice met; no logs; an entry without an index', (
    tester,
  ) async {
    final json = stateJson(inputs: [inputJson('2026-12-16', 5, 80)]);
    (json['ratings'] as List).add({'date': '2026-12-16', 'rating': 9300});
    json['targets'] = {'match': <String, dynamic>{}};
    await pumpScreen(tester, FakeCoach(state: json), ProgressScreen.new);
    expect(find.byIcon(Icons.check_circle), findsNothing);
    await tester.tap(find.text('2 logged'));
    await tester.pumpAndSettle();
    expect(find.byTooltip('Delete'), findsOneWidget);
    await tester.tapAt(const Offset(5, 5));
    await tester.pumpAndSettle();

    final met = stateJson(inputs: [inputJson('2026-12-16', 5, 80)]);
    await pumpScreen(tester, FakeCoach(state: met), ProgressScreen.new);
    await tab(tester, 'Practice');
    expect(find.byIcon(Icons.check_circle), findsNWidgets(2));

    final none = stateJson(inputs: []);
    await pumpScreen(tester, FakeCoach(state: none), ProgressScreen.new);
    await tab(tester, 'Practice');
    expect(find.text('No practice logs yet.'), findsOneWidget);
  });
}

Future<void> tab(WidgetTester tester, String name) async {
  await tester.tap(find.widgetWithText(Tab, name));
  await tester.pumpAndSettle();
}
