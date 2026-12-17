import 'package:cs2_coach/screens/reviews_screen.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_coach.dart';
import '../support/fake_player.dart';
import '../support/fixtures.dart';
import '../support/harness.dart';

void main() {
  testWidgets('no reviews yet', (tester) async {
    await pumpScreen(
      tester,
      FakeCoach(),
      (s) => ReviewsScreen(s, FakePlayer.new),
    );
    expect(find.text('No reviews yet'), findsOneWidget);
  });

  testWidgets('the list: done, pending, failed', (tester) async {
    final coach = FakeCoach(
      state: stateJson(
        reviews: [
          reviewJson(),
          reviewJson(id: '2', status: 'pending'),
          reviewJson(id: '3', status: 'failed'),
          reviewJson(id: '4', choice: 'skip'),
        ],
      ),
    );
    await pumpScreen(tester, coach, (s) => ReviewsScreen(s, FakePlayer.new));
    expect(find.text('Good stops.'), findsNWidgets(2));
    expect(find.textContaining('Claude is reviewing'), findsOneWidget);
    expect(find.text('The review failed.'), findsOneWidget);
    expect(find.text('1'), findsOneWidget);
    await tester.tap(find.text('The review failed.'));
    await tester.pumpAndSettle();
    expect(find.byType(ReviewScreen), findsNothing);
  });

  testWidgets('a review: video with marks, lists, a drill change', (
    tester,
  ) async {
    tester.view
      ..physicalSize = const Size(1000, 3000)
      ..devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final player = FakePlayer();
    final coach = FakeCoach(state: stateJson(reviews: [reviewJson()]));
    await pumpScreen(tester, coach, (s) => ReviewsScreen(s, () => player));
    await tester.tap(find.text('2026-12-16 · strafe'));
    await tester.pumpAndSettle();
    expect(player.opened.toString(), 'http://pc:8765/api/video/1765');
    expect(player.headers, {'X-CS2C-App': 't'});
    expect(find.byKey(const ValueKey('surface')), findsOneWidget);
    expect(find.text('0:00 / 10:00'), findsOneWidget);

    player.durations
      ..add(Duration.zero)
      ..add(const Duration(seconds: 620));
    player.positions.add(const Duration(seconds: 31));
    player.playings.add(true);
    await tester.pump();
    expect(find.text('0:31 / 10:20'), findsOneWidget);
    expect(find.text('late: stop sooner'), findsOneWidget);
    await tester.tap(find.byTooltip('Pause'));
    await tester.tap(find.text('early'));
    await tester.pump();
    expect(player.calls, ['pause', 'seek 9', 'pause']);
    player.playings.add(false);
    await tester.pump();
    await tester.tap(find.byTooltip('Play'));
    await tester.tap(find.byType(Slider));
    await tester.pump();
    expect(player.calls.sublist(3, 5), ['play', 'seek 310']);

    await tester.tap(find.text('Analysis'));
    await tester.pumpAndSettle();
    expect(find.text('stops'), findsOneWidget);
    expect(find.text('wide swings'), findsOneWidget);
    expect(find.text('crosshair'), findsOneWidget);
    expect(find.text('dm: more reps'), findsOneWidget);
    await tester.tap(find.text('Good stops.'));
    await tester.pumpAndSettle();
    expect(find.text('Good stops.'), findsNWidgets(2));
    await tester.tapAt(const Offset(10, 10));
    await tester.pumpAndSettle();
    await tester.tap(find.text('stops'));
    await tester.pumpAndSettle();
    expect(find.text('stops'), findsNWidgets(2));
    await tester.tapAt(const Offset(10, 10));
    await tester.pumpAndSettle();

    await tester.tap(find.text('Changes (1)'));
    await tester.pumpAndSettle();

    await tester.enterText(find.byType(TextField), 'only 9 min');
    await tester.tap(find.text('With my changes'));
    await settle(tester);
    expect(lastPost(coach), [
      'suggestion',
      {'id': '1765-0', 'choice': 'change', 'note': 'only 9 min'},
    ]);

    coach.state = stateJson(reviews: [reviewJson(choice: 'implement')]);
    await tester.tap(find.text('Implement'));
    await settle(tester);
    expect(
      tester.widget<FilledButton>(find.byType(FilledButton)).child,
      isA<Text>().having((t) => t.data, 'data', 'Implement'),
    );
    await tester.tap(find.text('Skip'));
    await settle(tester);
    expect(coach.posts.last.$2['choice'], 'skip');

    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(player.calls.last, 'dispose');
  });

  testWidgets('an early moment seeks to 0; a gone review is empty', (
    tester,
  ) async {
    final json = reviewJson();
    final review = json['review'] as Map<String, dynamic>;
    (review['moments'] as List).first['t'] = 0.5;
    final player = FakePlayer();
    final coach = FakeCoach(state: stateJson(reviews: [json]));
    final store = await pumpScreen(
      tester,
      coach,
      (s) => ReviewScreen(s, '1765', () => player),
    );
    await tester.tap(find.text('late'));
    await tester.pump();
    expect(player.calls, ['seek 0', 'pause']);
    coach.state = stateJson();
    await store.refresh();
    await tester.pump();
    expect(find.text('Right'), findsNothing);
    expect(find.text(' · '), findsOneWidget);
  });
}
