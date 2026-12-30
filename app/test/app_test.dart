import 'dart:io';

import 'package:cs2_coach/app.dart';
import 'package:cs2_coach/screens/callouts_screen.dart';
import 'package:cs2_coach/main.dart' as app;
import 'package:cs2_coach/screens/matches_screen.dart';
import 'package:cs2_coach/screens/plan_screen.dart';
import 'package:cs2_coach/screens/progress_screen.dart';
import 'package:cs2_coach/screens/reviews_screen.dart';
import 'package:cs2_coach/screens/today_screen.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:design_system/design_system.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'support/fake_coach.dart';
import 'support/fake_player.dart';
import 'support/fixtures.dart';

void main() {
  Future<CoachStore> start(WidgetTester tester, FakeCoach coach) async {
    final store = CoachStore(coach.api);
    addTearDown(store.dispose);
    await tester.pumpWidget(CoachApp(store: store, player: FakePlayer.new));
    return store;
  }

  testWidgets('loading, then the tabs on a phone', (tester) async {
    tester.view
      ..physicalSize = const Size(400, 800)
      ..devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final coach = FakeCoach(state: stateJson(reviews: [reviewJson()]));
    final store = await start(tester, coach);
    expect(find.byType(AppProgress), findsOneWidget);
    await store.refresh();
    await tester.pump();
    expect(find.byType(NavigationBar), findsOneWidget);
    expect(find.byType(TodayScreen), findsOneWidget);
    expect(find.text('1'), findsOneWidget);
    for (final (label, type) in [
      ('Plan', PlanScreen),
      ('Progress', ProgressScreen),
      ('Matches', MatchesScreen),
      ('Reviews', ReviewsScreen),
      ('Callouts', CalloutsScreen),
    ]) {
      await tester.tap(find.text(label).last);
      await tester.pumpAndSettle();
      expect(find.byType(type), findsOneWidget);
    }
  });

  testWidgets('the app is zoomed by Ctrl + on the desktop, not the phone', (
    tester,
  ) async {
    SharedPreferences.setMockInitialValues({});
    tester.view
      ..physicalSize = const Size(2880, 1800)
      ..devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final store = await start(tester, FakeCoach());
    await store.refresh();
    await tester.pump();
    // laid out on half the window, drawn twice as big
    expect(tester.getSize(find.byType(Scaffold)).width, 1440);
    await tester.sendKeyDownEvent(LogicalKeyboardKey.controlLeft);
    await tester.sendKeyEvent(LogicalKeyboardKey.equal);
    await tester.sendKeyUpEvent(LogicalKeyboardKey.controlLeft);
    await tester.pump();
    expect(find.text('Zoom 110 %'), findsOneWidget);
    expect(tester.getSize(find.byType(Scaffold)).width, closeTo(1309, 1));
    await tester.pumpWidget(const SizedBox());
    await tester.pump(const Duration(seconds: 10));
  }, variant: TargetPlatformVariant.only(TargetPlatform.linux));

  testWidgets(
    'the places at the top of a wide window; offline banner and retry',
    (tester) async {
      tester.view
        ..physicalSize = const Size(1400, 900)
        ..devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      final coach = FakeCoach();
      final store = await start(tester, coach);
      await store.refresh();
      await tester.pump();
      expect(find.byType(AppPlaces), findsOneWidget);
      await tester.tap(find.text('Plan'));
      await tester.pump();
      expect(find.byType(PlanScreen), findsOneWidget);
      coach.failing.add('/api/app/state');
      await tester.tap(find.byTooltip('Refresh'));
      await tester.pump();
      expect(find.textContaining('Offline:'), findsOneWidget);
      coach.failing.clear();
      await tester.tap(find.text('Retry'));
      await tester.pump();
      expect(find.textContaining('Offline:'), findsNothing);
    },
  );

  testWidgets('the coach out of reach at the start', (tester) async {
    final coach = FakeCoach()..failing.add('/api/app/state');
    final store = await start(tester, coach);
    await store.refresh();
    await tester.pump();
    expect(find.text('Offline'), findsOneWidget);
    await tester.tap(find.text('Address'));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('coach-address')), findsOneWidget);
    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();
    coach.failing.clear();
    await tester.tap(find.text('Retry'));
    await tester.pump();
    expect(find.byType(TodayScreen), findsOneWidget);
  });

  testWidgets('main boots the app', (tester) async {
    SharedPreferences.setMockInitialValues({});
    final dir = Directory.systemTemp.createTempSync('cs2c-main');
    addTearDown(() => dir.deleteSync(recursive: true));
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(
          const MethodChannel('plugins.flutter.io/path_provider'),
          (call) async => dir.path,
        );
    await app.main();
    await tester.pump();
    expect(find.byType(CoachApp), findsOneWidget);
    expect(app.store.sync, isNotNull);
    await tester.pumpWidget(const SizedBox());
    app.store.dispose();
  });
}
