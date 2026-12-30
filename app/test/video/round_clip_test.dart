import 'dart:async';

import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/video/round_clip.dart';
import 'package:design_system/design_system.dart';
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

  testWidgets('without a clip it says why and records it on a tap', (
    tester,
  ) async {
    var asked = 0;
    Future<void> record() async {
      if (++asked == 2) throw Exception('not now, his CS2 is running');
    }

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: RoundClip(
            player: FakePlayer.new,
            uri: null,
            headers: headers,
            status: 'Gave up after 3 failed recordings.',
            onRecord: record,
          ),
        ),
      ),
    );
    expect(find.text('Gave up after 3 failed recordings.'), findsOneWidget);
    expect(find.text(clipPending), findsNothing);
    await tester.tap(find.byKey(const ValueKey('clip-record-now')));
    await tester.pump();
    expect(find.textContaining('Recording started'), findsNothing);
    await tester.tap(find.byKey(const ValueKey('clip-record-now')));
    await tester.pump();
    expect(find.textContaining('his CS2 is running'), findsOneWidget);
  });

  testWidgets('the button is grey while it asks and the bar shows each step', (
    tester,
  ) async {
    final asking = Completer<void>();
    var asked = 0;
    Future<void> record() {
      asked++;
      return asking.future;
    }

    Widget host({ClipProgress? progress}) => MaterialApp(
      home: Scaffold(
        body: RoundClip(
          player: FakePlayer.new,
          uri: null,
          headers: headers,
          status: 'Waiting for the next background pass',
          progress: progress,
          onRecord: record,
        ),
      ),
    );
    bool enabled() => tester
        .widget<TextButton>(find.byKey(const ValueKey('clip-record-now')))
        .enabled;

    await tester.pumpWidget(host());
    expect(enabled(), isTrue);
    expect(find.byKey(const ValueKey('clip-progress')), findsNothing);
    await tester.tap(find.byKey(const ValueKey('clip-record-now')));
    await tester.pump();
    expect(enabled(), isFalse); // grey at once, before the coach answers
    await tester.tap(
      find.byKey(const ValueKey('clip-record-now')),
      warnIfMissed: false,
    );
    asking.complete();
    await tester.pump();
    expect(asked, 1);

    // the coach says it records: a bar, the step, the stage; still grey
    await tester.pumpWidget(
      host(
        progress: const ClipProgress('Recording clip 2 of 3, playing it', 4, 8),
      ),
    );
    expect(enabled(), isFalse);
    expect(find.text('Waiting for the next background pass'), findsNothing);
    expect(
      find.text('4/8 · Recording clip 2 of 3, playing it'),
      findsOneWidget,
    );
    expect(
      tester
          .widget<AppProgress>(find.byKey(const ValueKey('clip-progress')))
          .value,
      0.5,
    );

    // it ended without a clip: the button is back and the text says why
    await tester.pumpWidget(host());
    expect(enabled(), isTrue);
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
