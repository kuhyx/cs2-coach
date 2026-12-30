import 'package:cs2_coach/screens/today_screen.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_coach.dart';
import '../support/fixtures.dart';
import '../support/harness.dart';

const _line = 'AK 50%: mode 3, dot 3, impacts on.';

void main() {
  testWidgets('a spray session: its rung is the one line, never asked', (
    tester,
  ) async {
    final coach = FakeCoach(
      state: stateJson(
        active: liveJson(drill: 'spray')
          ..['rung'] = _line
          ..['ask_rung'] = true, // an older coach: still no question
      ),
    );
    await pumpScreen(tester, coach, TodayScreen.new);
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('rung-line')), findsOneWidget);
    expect(find.text(_line), findsOneWidget);
    expect(find.text('Drill nades'), findsNothing); // the list, week, rating go
    await tester.tap(find.text(_line), warnIfMissed: false);
    await tester.pumpAndSettle();
    expect(find.byType(TextField), findsNothing);
    expect(find.byType(Dialog), findsNothing);
    expect(coach.posts, isEmpty);
  });
}
