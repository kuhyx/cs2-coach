import 'package:cs2_coach/screens/reviews_screen.dart';
import 'package:cs2_coach/video/review_video.dart';
import 'package:flutter/services.dart';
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

  testWidgets('a review: the video over the whole screen, then the lists', (
    tester,
  ) async {
    tester.view
      ..physicalSize = const Size(1000, 3000)
      ..devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final chrome = <String>[];
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
      SystemChannels.platform,
      (call) async {
        if (call.method.startsWith('SystemChrome.set') &&
            !call.method.contains(RegExp('Switcher|OverlayStyle'))) {
          chrome.add('${call.method.substring(13)} ${call.arguments}');
        }
        return null;
      },
    );
    addTearDown(
      () => tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
        SystemChannels.platform,
        null,
      ),
    );
    final player = FakePlayer();
    final coach = FakeCoach(state: stateJson(reviews: [reviewJson()]));
    await pumpScreen(tester, coach, (s) => ReviewsScreen(s, () => player));
    await tester.tap(find.text('2026-12-16 · strafe'));
    await tester.pumpAndSettle();
    expect(player.opened.toString(), 'http://pc:8765/api/video/1765');
    expect(player.headers, {'X-CS2C-App': 't'});
    expect(find.byKey(const ValueKey('surface')), findsOneWidget);
    expect(find.byType(AppBar), findsNothing);
    expect(find.byType(TabBar), findsNothing);
    expect(chrome, [
      'setPreferredOrientations [DeviceOrientation.landscapeLeft, '
          'DeviceOrientation.landscapeRight]',
      'setEnabledSystemUIMode SystemUiMode.immersiveSticky',
    ]);
    expect(find.text('0:00 / 10:00'), findsOneWidget);
    expect(find.text('Next 0:10 · early'), findsOneWidget);

    player.durations
      ..add(Duration.zero)
      ..add(const Duration(seconds: 620));
    player.positions.add(const Duration(seconds: 5));
    await tester.pump();
    await tester.tap(find.text('Next 0:10 · early'));
    await tester.pump();
    expect(player.calls, ['seek 9', 'pause']);
    player.positions.add(const Duration(seconds: 31));
    await tester.pump();
    expect(find.text('0:31 / 10:20'), findsOneWidget);
    expect(find.textContaining('Next'), findsNothing);
    expect(find.text('stop sooner'), findsNothing);
    await tester.tap(find.text('late'));
    await tester.pumpAndSettle();
    expect(player.calls.last, 'pause');
    expect(find.text('stop sooner'), findsOneWidget);
    await tester.tapAt(const Offset(10, 10));
    await tester.pumpAndSettle();

    player.playings.add(true);
    await tester.pump();
    await tester.tap(find.byTooltip('Pause'));
    await tester.pump(controlsShow);
    expect(find.byType(Slider), findsNothing);
    await tester.tapAt(const Offset(500, 1000));
    await tester.pump();
    expect(find.byType(Slider), findsOneWidget);
    await tester.tapAt(const Offset(500, 1000));
    await tester.pump();
    expect(find.byType(Slider), findsNothing);
    player.playings.add(false);
    await tester.pump(controlsShow);
    await tester.tap(find.byTooltip('Play'));
    await tester.tap(find.byType(Slider));
    await tester.pump();
    expect(player.calls.sublist(2), ['pause', 'pause', 'play', 'seek 310']);

    await tester.drag(find.byType(ReviewVideo), const Offset(0, 20));
    await tester.drag(find.byType(ReviewVideo), const Offset(0, -200));
    await tester.pumpAndSettle();
    expect(find.byType(AppBar), findsNothing);
    chrome.clear();
    await tester.fling(find.byType(ReviewVideo), const Offset(-300, 0), 1000);
    await tester.pumpAndSettle();
    expect(find.byType(AppBar), findsOneWidget);
    expect(chrome, [
      'setPreferredOrientations []',
      'setEnabledSystemUIMode SystemUiMode.edgeToEdge',
    ]);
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

    await tester.tap(find.text('Video'));
    await tester.pumpAndSettle();
    expect(find.byType(AppBar), findsNothing);
    await tester.fling(find.byType(ReviewVideo), const Offset(0, 300), 1000);
    await tester.pumpAndSettle();
    expect(find.byType(ReviewScreen), findsNothing);
    expect(player.calls.last, 'dispose');
    expect(chrome.last, 'setEnabledSystemUIMode SystemUiMode.edgeToEdge');
  });

  testWidgets('the Notes button on the video opens the analysis', (
    tester,
  ) async {
    final player = FakePlayer();
    final coach = FakeCoach(state: stateJson(reviews: [reviewJson()]));
    await pumpScreen(tester, coach, (s) => ReviewsScreen(s, () => player));
    await tester.tap(find.text('2026-12-16 · strafe'));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('review-notes')));
    await tester.pumpAndSettle();
    expect(find.text('Summary'), findsOneWidget);
    expect(find.byType(AppBar), findsOneWidget);
  });

  testWidgets('a swipe right leaves the video too', (tester) async {
    final player = FakePlayer();
    final coach = FakeCoach(state: stateJson(reviews: [reviewJson()]));
    await pumpScreen(tester, coach, (s) => ReviewsScreen(s, () => player));
    await tester.tap(find.text('2026-12-16 · strafe'));
    await tester.pumpAndSettle();
    await tester.fling(find.byType(ReviewVideo), const Offset(300, 0), 1000);
    await tester.pumpAndSettle();
    expect(find.byType(ReviewScreen), findsNothing);
  });

  testWidgets('on the desktop: Space plays and pauses, Esc leaves', (
    tester,
  ) async {
    final player = FakePlayer();
    final coach = FakeCoach(state: stateJson(reviews: [reviewJson()]));
    await pumpScreen(tester, coach, (s) => ReviewsScreen(s, () => player));
    await tester.tap(find.text('2026-12-16 · strafe'));
    await tester.pumpAndSettle();
    player.calls.clear();
    await tester.sendKeyEvent(LogicalKeyboardKey.space);
    player.playings.add(true);
    await tester.pump();
    await tester.sendKeyEvent(LogicalKeyboardKey.space);
    expect(player.calls, ['play', 'pause']);
    await tester.sendKeyEvent(LogicalKeyboardKey.escape);
    await tester.pumpAndSettle();
    expect(find.byType(ReviewScreen), findsNothing);
  });

  testWidgets('an early moment seeks to 0; a gone review is empty', (
    tester,
  ) async {
    final json = reviewJson();
    final review = json['review'] as Map<String, dynamic>;
    (review['moments'] as List).first['t'] = 0.9;
    final player = FakePlayer();
    final coach = FakeCoach(state: stateJson(reviews: [json]));
    final store = await pumpScreen(
      tester,
      coach,
      (s) => ReviewScreen(s, '1765', () => player),
    );
    await tester.tap(find.text('Next 0:00 · late'));
    await tester.pump();
    expect(player.calls, ['seek 0', 'pause']);
    coach.state = stateJson();
    await store.refresh();
    await tester.pump();
    expect(find.text('Right'), findsNothing);
    expect(find.text(' · '), findsOneWidget);
  });
}
