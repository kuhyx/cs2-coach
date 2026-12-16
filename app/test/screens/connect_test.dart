import 'package:cs2_coach/app.dart';
import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/screens/today_screen.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../support/fake_coach.dart';
import '../support/fake_player.dart';

void main() {
  setUp(() => SharedPreferences.setMockInitialValues({}));

  Future<CoachStore> start(WidgetTester tester, FakeCoach coach) async {
    final store = CoachStore(coach.api);
    addTearDown(store.dispose);
    await tester.pumpWidget(CoachApp(store: store, player: FakePlayer.new));
    await store.refresh();
    await tester.pump();
    return store;
  }

  Future<void> type(WidgetTester tester, String address, String token) async {
    await tester.enterText(
      find.byKey(const ValueKey('coach-address')),
      address,
    );
    await tester.enterText(find.byKey(const ValueKey('coach-token')), token);
    await tester.tap(find.text('Connect').last);
    await tester.pumpAndSettle();
  }

  testWidgets('no token: connect, a refused token, then the right one', (
    tester,
  ) async {
    final coach = FakeCoach()..token = 'secret';
    coach.api.config = const CoachConfig(baseUrl: 'http://pc:8765', token: '');
    final store = await start(tester, coach);
    expect(find.text('Connect to your coach'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('connect-start')));
    await tester.pumpAndSettle();
    expect(find.text('http://pc:8765'), findsOneWidget);
    await type(tester, '', '');
    expect(find.text('Type the address and the token.'), findsOneWidget);
    await type(tester, '10.8.0.1', 'wrong');
    expect(
      find.text('The coach refused the token: copy it again.'),
      findsOneWidget,
    );
    await type(tester, '10.8.0.1', ' secret ');
    expect(find.byType(AlertDialog), findsNothing);
    expect(find.byType(TodayScreen), findsOneWidget);
    expect(store.api.config.baseUrl, 'http://10.8.0.1:8765');
    final prefs = await SharedPreferences.getInstance();
    expect(prefs.getString('coach_token'), 'secret');
  });

  testWidgets('the app bar changes the address; no answer is said', (
    tester,
  ) async {
    final coach = FakeCoach();
    await start(tester, coach);
    await tester.tap(find.byTooltip('Coach connection'));
    await tester.pumpAndSettle();
    coach.failing.add('/api/app/state');
    await type(tester, 'pc', 't');
    expect(find.textContaining('No answer: HTTP 500'), findsOneWidget);
    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();
    expect(find.byType(AlertDialog), findsNothing);
  });

  testWidgets('the token submits from the keyboard', (tester) async {
    await start(tester, FakeCoach());
    await tester.tap(find.byTooltip('Coach connection'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const ValueKey('coach-token')), 't');
    await tester.testTextInput.receiveAction(TextInputAction.done);
    await tester.pumpAndSettle();
    expect(find.byType(AlertDialog), findsNothing);
  });
}
