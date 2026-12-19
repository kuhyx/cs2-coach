import 'package:cs2_coach/video/round_clip.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_player.dart';

void main() {
  final clip = Uri.parse('http://coach/api/clip/7/1234');
  const headers = {'X-CS2C-App': 't'};

  Widget host(FakePlayer fake, Uri? uri) => MaterialApp(
    home: Scaffold(
      body: RoundClip(player: () => fake, uri: uri, headers: headers),
    ),
  );

  testWidgets('without a clip it says it is recorded soon', (tester) async {
    final fake = FakePlayer();
    await tester.pumpWidget(host(fake, null));
    expect(find.text(clipPending), findsOneWidget);
    expect(find.byType(Slider), findsNothing);
    expect(fake.opened, isNull);
    expect(fake.calls, isEmpty);
    await tester.pumpWidget(const SizedBox());
    expect(fake.calls, isEmpty);
  });

  testWidgets('opens paused at 1x, plays and pauses', (tester) async {
    final fake = FakePlayer();
    await tester.pumpWidget(host(fake, clip));
    expect(fake.opened, clip);
    expect(fake.headers, headers);
    expect(fake.calls, ['rate 1.0', 'pause']);
    expect(find.text('1×'), findsOneWidget);
    expect(find.text('0:00 / 0:08'), findsOneWidget);
    fake.calls.clear();

    await tester.tap(find.byTooltip('Play'));
    expect(fake.calls, ['play']);
    fake.playings.add(true);
    await tester.pump();
    await tester.tap(find.byTooltip('Pause'));
    expect(fake.calls, ['play', 'pause']);
    fake.playings.add(false);
    await tester.pump();
    expect(find.byTooltip('Play'), findsOneWidget);
  });

  testWidgets('the speed chip cycles 0.25x, 0.5x, 1x', (tester) async {
    final fake = FakePlayer();
    await tester.pumpWidget(host(fake, clip));
    fake.calls.clear();
    for (final label in ['0.25×', '0.5×', '1×', '0.25×']) {
      await tester.tap(find.byKey(const ValueKey('clip-rate')));
      await tester.pump();
      expect(find.text(label), findsOneWidget);
    }
    expect(fake.calls, ['rate 0.25', 'rate 0.5', 'rate 1.0', 'rate 0.25']);
  });

  testWidgets('the slider follows the player and seeks', (tester) async {
    final fake = FakePlayer();
    await tester.pumpWidget(host(fake, clip));
    fake.durations
      ..add(Duration.zero)
      ..add(const Duration(seconds: 10));
    fake.positions.add(const Duration(seconds: 3));
    await tester.pump();
    expect(find.text('0:03 / 0:10'), findsOneWidget);
    expect(tester.widget<Slider>(find.byType(Slider)).value, 3);
    fake.calls.clear();

    await tester.tap(find.byType(Slider));
    expect(fake.calls.single, startsWith('seek '));
    expect(fake.calls.single, isNot('seek 3'));
  });

  testWidgets('a clip that arrives later opens, a lost one pauses', (
    tester,
  ) async {
    final fake = FakePlayer();
    await tester.pumpWidget(host(fake, null));
    await tester.pumpWidget(host(fake, clip));
    expect(fake.opened, clip);
    await tester.tap(find.byKey(const ValueKey('clip-rate')));
    await tester.pumpWidget(host(fake, Uri.parse('http://coach/api/clip/8/1')));
    expect(find.text('1×'), findsOneWidget);
    fake.calls.clear();
    await tester.pumpWidget(host(fake, null));
    expect(find.text(clipPending), findsOneWidget);
    expect(fake.calls, ['pause']);
    await tester.pumpWidget(const SizedBox());
    expect(fake.calls, ['pause', 'dispose']);
  });
}
