import 'package:cs2_coach/screens/today_screen.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_coach.dart';
import '../support/fixtures.dart';
import '../support/harness.dart';

void main() {
  testWidgets("today's drills start on the PC", (tester) async {
    final coach = FakeCoach();
    await pumpScreen(tester, coach, TodayScreen.new);
    expect(find.text('Drill strafe'), findsOneWidget);
    expect(find.text('Drill dm'), findsOneWidget);
    expect(find.text('Drill peeks'), findsOneWidget);
    expect(find.textContaining('Focus: gate strafe'), findsOneWidget);
    expect(find.textContaining('Passed: warm-up'), findsOneWidget);
    expect(find.text('2/3 · 25′'), findsOneWidget);
    expect(find.text('Drill week'), findsOneWidget);
    expect(find.textContaining('Month 1: Base'), findsOneWidget);
    expect(find.textContaining('9100 · plan today'), findsOneWidget);
    await tester.tap(find.text('Drill peeks'));
    await tester.pumpAndSettle();
    expect(find.text('Gate: gate peeks'), findsOneWidget);
    expect(find.text('where peeks'), findsOneWidget);
    await tester.tapAt(const Offset(10, 10));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('start-peeks')));
    await settle(tester);
    expect(lastPost(coach), [
      'start',
      {'drill': 'peeks'},
    ]);
  });

  testWidgets('a crashed drill resumes with the minutes it had left', (
    tester,
  ) async {
    final coach = FakeCoach(
      state: stateJson()..['resume'] = {'peeks': 7, 'bad': 'x'},
    );
    await pumpScreen(tester, coach, TodayScreen.new);
    expect(find.text('7′'), findsOneWidget);
    expect(find.byTooltip('Resume in CS2 on the PC: 7′ left'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('start-peeks')));
    await tester.pump();
    expect(find.textContaining('Resuming Drill peeks'), findsOneWidget);
    await settle(tester);
    expect(lastPost(coach), [
      'start',
      {'drill': 'peeks'},
    ]);
  });

  testWidgets('the next days play ahead, done on their day', (tester) async {
    tester.view.physicalSize = const Size(1000, 3000);
    addTearDown(tester.view.reset);
    final coach = FakeCoach();
    await pumpScreen(tester, coach, TodayScreen.new);
    await tester.tap(find.byKey(const ValueKey('ahead')));
    await tester.pumpAndSettle();
    expect(find.text('Play ahead'), findsOneWidget);
    expect(find.text('Thu 17 Dec'), findsOneWidget);
    expect(find.text('Tue 22 Dec'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('ahead-2026-12-17-dm')));
    await tester.pump();
    expect(find.textContaining('Starting Drill dm for Thu 17 Dec'), findsOne);
    await settle(tester);
    expect(lastPost(coach), [
      'start',
      {'drill': 'dm', 'day': '2026-12-17'},
    ]);
  });

  testWidgets('before the start; a rating is logged', (tester) async {
    final coach = FakeCoach(state: stateJson(today: '2026-12-01'));
    await pumpScreen(tester, coach, TodayScreen.new);
    expect(find.text('Starts in 14 d'), findsOneWidget);
    await tester.ensureVisible(find.byTooltip('Log rating'));
    await tester.tap(find.byTooltip('Log rating'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();
    expect(coach.posts, isEmpty);
    await tester.tap(find.byTooltip('Log rating'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const ValueKey('number')), '9400');
    await tester.tap(find.text('Save'));
    await settle(tester);
    expect(lastPost(coach), [
      'rating',
      {'rating': 9400.0, 'date': '2026-12-01'},
    ]);
  });

  testWidgets('no ratings and no plan weeks', (tester) async {
    final json = stateJson()
      ..['ratings'] = <dynamic>[]
      ..['plan'] = {
        'start_date': '2026-12-15',
        'drills': [drillJson('strafe')],
      };
    await pumpScreen(tester, FakeCoach(state: json), TodayScreen.new);
    expect(find.text('This week'), findsOneWidget);
    expect(find.textContaining('– · plan today'), findsOneWidget);
  });

  testWidgets('the live card finishes and aborts', (tester) async {
    tester.view.physicalSize = const Size(1000, 3000);
    addTearDown(tester.view.reset);
    final coach = FakeCoach(state: stateJson(active: liveJson()));
    await pumpScreen(tester, coach, TodayScreen.new);
    expect(find.text('Drill strafe · '), findsNothing);
    expect(find.text('Not verified'), findsOneWidget);
    expect(find.text('2:05'), findsOneWidget);
    expect(find.textContaining('score 12.5'), findsOneWidget);
    final start = tester.widget<IconButton>(
      find.byKey(const ValueKey('start-peeks')),
    );
    expect(start.onPressed, isNull);

    await tester.tap(find.text('Finish'));
    await settle(tester);
    expect(lastPost(coach), ['finish', <String, dynamic>{}]);

    coach.postReplies['finish'] = (409, {'error': 'score'});
    await tester.tap(find.text('Finish'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const ValueKey('number')), '14');
    await tester.tap(find.text('Save'));
    await settle(tester);
    expect(lastPost(coach), [
      'finish',
      {'value': 14.0},
    ]);

    coach.postReplies['finish'] = (409, {'error': 'unverified'});
    await tester.tap(find.text('Finish'));
    await tester.pump();
    expect(find.textContaining('Not verified yet'), findsOneWidget);
    await settle(tester);

    await tester.tap(find.text('Abort'));
    await settle(tester);
    expect(coach.posts.last.$1, 'abort');
  });

  testWidgets('a verified self-scored drill asks for the score', (
    tester,
  ) async {
    final coach = FakeCoach(
      state: stateJson(
        active: liveJson(stage: 'score', verified: true, drill: 'gone'),
      ),
    );
    await pumpScreen(tester, coach, TodayScreen.new);
    expect(find.text('Verified'), findsOneWidget);
    expect(find.textContaining('type your result'), findsOneWidget);
    await tester.tap(find.text('Finish'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Cancel'));
    await settle(tester);
    expect(coach.posts, isEmpty);
  });
}
