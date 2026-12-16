import 'package:cs2_coach/app.dart';
import 'package:cs2_coach/screens/steam_dialog.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_coach.dart';
import '../support/fake_player.dart';
import '../support/harness.dart';

const _poll = Duration(seconds: 2);

Future<void> _open(WidgetTester tester, FakeCoach coach) async {
  tester.view
    ..physicalSize = const Size(1000, 900)
    ..devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  final store = CoachStore(coach.api);
  addTearDown(store.dispose);
  await tester.pumpWidget(CoachApp(store: store, player: FakePlayer.new));
  await store.refresh();
  await tester.pump();
  await tester.tap(find.byKey(const ValueKey('steam-connect')));
  await tester.pumpAndSettle();
}

Future<void> _logIn(WidgetTester tester) async {
  await tester.enterText(find.byKey(const ValueKey('steam-account')), ' me ');
  await tester.enterText(find.byKey(const ValueKey('steam-password')), 'pw');
  await tester.testTextInput.receiveAction(TextInputAction.done);
  await tester.pump();
}

Future<void> _close(WidgetTester tester) async {
  await tester.tap(find.text('Close'));
  await tester.pumpAndSettle();
}

void main() {
  test("Steam's errors in words", () {
    expect(steamWhy('InvalidPassword'), contains('password'));
    expect(steamWhy('RateLimitExceeded'), contains('too many'));
    expect(steamWhy('TwoFactorCodeMismatch'), 'wrong code');
    expect(steamWhy(''), '?');
    expect(steamWhy('Odd'), 'Odd');
  });

  testWidgets('the button shows only without a working token', (tester) async {
    final coach = FakeCoach();
    final store = await loaded(tester, coach);
    expect(store.steamToken, 'ok');
    coach.steamToken = 'expired';
    await store.refresh();
    expect(store.steamToken, 'expired');
    coach.failing.add('/api/health');
    await store.refresh();
    expect(store.steamToken, isNull);
    expect(store.error, isNull);
    coach.failing.clear();
    await tester.pumpWidget(CoachApp(store: store, player: FakePlayer.new));
    await store.refresh();
    await tester.pump();
    expect(find.text('Steam login expired'), findsOneWidget);
    coach.steamToken = 'ok';
    await store.refresh();
    await tester.pump();
    expect(find.byKey(const ValueKey('steam-connect')), findsNothing);
  });

  testWidgets('password, the mailed code, connected', (tester) async {
    final coach = FakeCoach()..steamToken = 'missing';
    await _open(tester, coach);
    expect(find.text('Connect Steam'), findsOneWidget);
    expect(find.text(steamLabel), findsOneWidget);
    await _logIn(tester);
    expect(lastPost(coach), [
      'steam_login',
      {'account': 'me', 'password': 'pw'},
    ]);
    expect(find.text('Logging in to Steam…'), findsOneWidget);
    for (final (state, text) in [
      ('link', 'Steam mailed you a link'),
      ('approve', 'Tap Approve'),
    ]) {
      coach.login = {'state': state};
      await tester.pump(_poll);
      expect(find.textContaining(text), findsOneWidget);
    }
    coach.failing.add('/api/health');
    await tester.pump(_poll);
    coach.failing.clear();
    coach.login = {'state': 'code', 'email': 'gmail.com'};
    await tester.pump(_poll);
    expect(find.textContaining('to your gmail.com address'), findsOneWidget);
    await tester.enterText(find.byKey(const ValueKey('steam-code')), ' ab1 ');
    await tester.tap(find.text('Log in'));
    await tester.pump();
    expect(lastPost(coach), [
      'steam_code',
      {'code': 'ab1'},
    ]);
    coach.login = {'state': 'code', 'retry': true, 'email': true};
    await tester.pump(_poll);
    expect(find.textContaining('Wrong code'), findsOneWidget);
    expect(find.text('Type the Steam Guard code:'), findsOneWidget);
    await tester.enterText(find.byKey(const ValueKey('steam-code')), 'cd2');
    coach.login = {'state': 'checking'};
    await tester.testTextInput.receiveAction(TextInputAction.done);
    await tester.pump();
    expect(find.text('Checking the code…'), findsOneWidget);
    coach
      ..login = {'state': 'ok'}
      ..steamToken = 'ok';
    await tester.pump(_poll);
    await tester.pump();
    expect(find.textContaining('Connected.'), findsOneWidget);
    await _close(tester);
    expect(find.byKey(const ValueKey('steam-connect')), findsNothing);
  });

  testWidgets('a failed login tries again; a silent coach is said', (
    tester,
  ) async {
    final coach = FakeCoach()..steamToken = 'missing';
    await _open(tester, coach);
    coach.login = {'state': 'error', 'error': 'InvalidPassword'};
    await tester.tap(find.text('Log in'));
    await tester.pump();
    expect(find.textContaining('wrong account name'), findsOneWidget);
    await tester.tap(find.text('Try again'));
    await tester.pump();
    coach.failing.add('/api/steam_login');
    await _logIn(tester);
    expect(find.textContaining('did not answer'), findsOneWidget);
    coach.login = {'state': 'waiting'};
    await _close(tester);
  });

  testWidgets('closing mid-login stops following it', (tester) async {
    final coach = FakeCoach()..steamToken = 'missing';
    await _open(tester, coach);
    coach.login = {'state': 'waiting'};
    await _logIn(tester);
    await _close(tester);
    await tester.pump(_poll * 3);
    expect(find.byType(SteamDialog), findsNothing);
  });
}
