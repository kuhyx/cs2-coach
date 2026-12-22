import 'package:cs2_coach/screens/today_screen.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_coach.dart';
import '../support/fixtures.dart';
import '../support/harness.dart';

const _line = 'AK 50%: mode 3, dot 3, impacts on.';

FakeCoach _spray({required bool ask, required double started}) => FakeCoach(
  state: stateJson(
    active: liveJson(drill: 'spray')
      ..['started'] = started
      ..['rung'] = _line
      ..['ask_rung'] = ask,
  ),
);

void main() {
  testWidgets('a spray session: its rung is the one line, asked once', (
    tester,
  ) async {
    final coach = _spray(ask: true, started: 2000);
    final store = await pumpScreen(tester, coach, TodayScreen.new);
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('rung-line')), findsOneWidget);
    expect(find.text(_line), findsOneWidget);
    expect(find.text('Drill nades'), findsNothing); // the list, week, rating go
    expect(find.text('Drill week'), findsNothing);
    expect(find.text('Spray ladder: your rung'), findsOneWidget);
    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();
    expect(coach.posts, isEmpty);
    // a poll does not ask again; a tap does
    await store.refresh();
    await tester.pumpAndSettle();
    expect(find.text('Spray ladder: your rung'), findsNothing);
    await tester.tap(find.byKey(const ValueKey('rung-line')));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const ValueKey('number')), '13');
    await tester.tap(find.text('Save'));
    await settle(tester);
    expect(lastPost(coach), [
      'rung',
      {'value': 13},
    ]);
  });

  testWidgets('a known rung is shown and never asked', (tester) async {
    final coach = _spray(ask: false, started: 3000);
    await pumpScreen(tester, coach, TodayScreen.new);
    await tester.pumpAndSettle();
    expect(find.text(_line), findsOneWidget);
    expect(find.text('Spray ladder: your rung'), findsNothing);
    await tester.tap(find.byKey(const ValueKey('rung-line')));
    await tester.pumpAndSettle();
    expect(find.text('Spray ladder: your rung'), findsNothing);
    expect(coach.posts, isEmpty);
  });
}
