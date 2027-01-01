import 'package:cs2_coach/screens/today_screen.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fake_coach.dart';
import '../support/fixtures.dart';
import '../support/harness.dart';

const _line = 'Joining the server, auto-restart in 36 s';

void main() {
  testWidgets('a start shows one sentence for the ticks, then the ticks', (
    tester,
  ) async {
    final coach = FakeCoach(
      state: stateJson(active: liveJson()..['wait'] = _line),
    );
    await pumpScreen(tester, coach, TodayScreen.new);
    await tester.pumpAndSettle();
    expect(find.text(_line), findsOneWidget);
    for (final tick in ['CS2', 'Link', 'Map', 'Unverified']) {
      expect(find.text(tick), findsNothing);
    }
    expect(find.text('Finish'), findsOneWidget);
    expect(find.text('Abort'), findsOneWidget);

    // on the map: the coach sends no "wait" any more
    coach.state = stateJson(active: liveJson());
    await tester.pump(const Duration(seconds: 3));
    await tester.pumpAndSettle();
    expect(find.text(_line), findsNothing);
    for (final tick in ['CS2', 'Link', 'Map', 'Unverified']) {
      expect(find.text(tick), findsOneWidget);
    }
  });
}
