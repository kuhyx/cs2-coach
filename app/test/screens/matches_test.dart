import 'package:cs2_coach/map/replay_view.dart';
import 'package:cs2_coach/screens/matches_screen.dart';
import 'package:cs2_coach/services/player_scope.dart';
import 'package:cs2_coach/video/round_clip.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_coach.dart';
import '../support/fake_player.dart';
import '../support/fixtures.dart';
import '../support/harness.dart';

void main() {
  testWidgets('no matches yet; fetching asks the PC', (tester) async {
    final coach = FakeCoach(state: stateJson(matches: []));
    await pumpScreen(tester, coach, MatchesScreen.new);
    expect(find.text('No matches yet'), findsOneWidget);
    await tester.tap(find.text('Fetch new matches'));
    await settle(tester);
    expect(coach.posts.single.$1, 'ingest');
  });

  testWidgets('a match: its report, then a flagged round on the map', (
    tester,
  ) async {
    tester.view
      ..physicalSize = const Size(1200, 2400)
      ..devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final json = stateJson();
    final verdict =
        (json['matches'] as List).first['verdict'] as Map<String, dynamic>;
    (verdict['bad'] as List).add({'text': 'no drill'});
    final coach = FakeCoach(state: json);
    await pumpScreen(tester, coach, MatchesScreen.new);
    expect(find.text('Mirage · 13-11-– · ADR 94'), findsOneWidget);
    expect(find.text('MIR'), findsOneWidget);
    await tester.tap(find.text('Mirage · 13-11-– · ADR 94'));
    await tester.pumpAndSettle();
    expect(find.text('Mirage · 2026-12-15'), findsOneWidget);
    expect(find.text('Drill: strafe'), findsOneWidget);
    expect(find.text('no drill'), findsOneWidget);
    await tester.tap(find.text('no drill'));
    await tester.pumpAndSettle();
    expect(find.text('To fix'), findsOneWidget);
    await tester.tapAt(const Offset(10, 10));
    await tester.pumpAndSettle();
    await tester.tap(find.byType(InkWell).first);
    await tester.pumpAndSettle();
    expect(find.text('Verdict'), findsNWidgets(3));
    await tester.tapAt(const Offset(10, 10));
    await tester.pumpAndSettle();

    await tester.tap(find.text('Numbers'));
    await tester.pumpAndSettle();
    expect(find.text('K/D 1.18'), findsOneWidget);
    expect(find.text('Rounds 19'), findsOneWidget);
    expect(find.text('35.3 (≤ 15)'), findsOneWidget);
    expect(find.text('94.1 (≥ 80)'), findsOneWidget);
    expect(find.text('Openings'), findsNothing);

    await tester.tap(find.text('Rounds'));
    await tester.pumpAndSettle();
    expect(find.textContaining('B × 3'), findsOneWidget);
    String? copied;
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
      SystemChannels.platform,
      (call) async {
        if (call.method == 'Clipboard.setData') {
          copied = (call.arguments as Map)['text'] as String?;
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
    await tester.tap(find.byKey(const ValueKey('map-0')));
    await tester.pumpAndSettle();
    final view = tester.widget<ReplayView>(find.byType(ReplayView));
    expect(view.initialRound, 1);
    expect(view.note, 'lost opening duel, at TRamp');

    // a round's review: how to watch it, the note, its time
    await tester.tap(find.text('Rounds'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Tap a round to review it'), findsOneWidget);
    await tester.tap(find.text('lost opening duel'));
    await tester.pumpAndSettle();
    expect(find.text('Review round 2'), findsOneWidget);
    // the replay is right here, on the flag's round (number 1), paused
    final review = tester.widget<ReplayView>(find.byType(ReplayView));
    expect((review.initialRound, review.moment, review.start), (0, 1.5, -5));
    expect(find.byTooltip('Play'), findsOneWidget);
    expect(find.textContaining('Counted: 0 min'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('back-to-it')));
    await tester.pump();
    expect(find.textContaining('Watch → Your Matches → Mirage'), findsNothing);
    await tester.tap(find.text('Watch it in CS2 instead'));
    await tester.pumpAndSettle();
    expect(
      find.textContaining('Watch → Your Matches → Mirage'),
      findsOneWidget,
    );
    await tester.tap(find.byKey(const ValueKey('copy-cmd')));
    await tester.pump();
    expect(copied, 'demo_gototick 12615');
    await tester.pumpAndSettle();
    final done = find.byKey(const ValueKey('review-done'));
    expect(tester.widget<FilledButton>(done).onPressed, isNull);
    await tester.enterText(
      find.byKey(const ValueKey('review-note')),
      ' wait for the flash ',
    );
    await tester.pump();
    await tester.tap(done);
    await settle(tester);
    final (action, body) = coach.posts.last;
    expect(action, 'review');
    expect(body..remove('seconds'), {
      'match': 'm1',
      'tick': 12615,
      'round': 2,
      'note': 'wait for the flash',
      'date': '2026-12-16',
      'answers': <Object>[], // no guide: no questions
    });
    expect(find.text('Review round 2'), findsNothing);
  });

  testWidgets('a reviewed round shows done, last, with its note; it reopens '
      'with that note to edit; a failed save stays', (tester) async {
    tester.view
      ..physicalSize = const Size(1000, 2400)
      ..devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final json = stateJson();
    final m = (json['matches'] as List).first as Map<String, dynamic>;
    (m['flagged_rounds'] as List).add({
      'round': 5,
      'tick': 30000,
      'place': 'BDoors',
      'why': 'shot while moving',
      'cmd': 'demo_gototick 30000',
    });
    // saved against an older analysis: its tick moved, its round did not
    json['match_reviews'] = [
      {
        'match': 'm1',
        'tick': 12000,
        'round': 2,
        'date': '2026-12-15',
        'note': 'old',
      },
      {
        'match': 'm1',
        'tick': 12600,
        'round': 2,
        'date': '2026-12-16',
        'note': 'jiggle\nand flash',
      },
    ];
    final coach = FakeCoach(state: json)..failing.add('/api/review');
    await pumpScreen(
      tester,
      coach,
      (store) =>
          MatchScreen(store: store, match: store.state!.matches.first, tab: 2),
    );
    // the tick stands on the circle in the words' colour, as a number does: a
    // green one could not be seen on the accent
    final tick = find.byIcon(Icons.check);
    expect(tick, findsOneWidget);
    expect(tester.widget<Icon>(tick).color, isNull);
    final scheme = Theme.of(tester.element(tick)).colorScheme;
    expect(IconTheme.of(tester.element(tick)).color, scheme.onPrimaryContainer);
    expect(find.text('Reviewed 2026-12-16: jiggle and flash'), findsOneWidget);
    // the open round first, the reviewed one after it
    expect(
      tester.getTopLeft(find.text('shot while moving')).dy,
      lessThan(tester.getTopLeft(find.text('lost opening duel')).dy),
    );
    await tester.tap(find.text('lost opening duel'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Reviewed 2026-12-16'), findsWidgets);
    expect(find.byKey(const ValueKey('reviewed')), findsOneWidget);
    final note = find.byKey(const ValueKey('review-note'));
    expect(
      tester.widget<TextField>(note).controller!.text,
      'jiggle\nand flash',
    );
    expect(
      tester
          .widget<FilledButton>(find.byKey(const ValueKey('review-done')))
          .onPressed,
      isNotNull,
    );
    await tester.enterText(note, 'jiggle\nand flash, then peek');
    await tester.pump();
    await tester.tap(find.byKey(const ValueKey('review-done')));
    await settle(tester);
    expect(find.text('Review round 2'), findsOneWidget);
  });

  testWidgets('an unreviewed round opens with an empty note', (tester) async {
    tester.view
      ..physicalSize = const Size(1000, 2400)
      ..devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final coach = FakeCoach(state: stateJson());
    await pumpScreen(
      tester,
      coach,
      (store) =>
          MatchScreen(store: store, match: store.state!.matches.first, tab: 2),
    );
    expect(find.byIcon(Icons.check), findsNothing);
    await tester.tap(find.text('lost opening duel'));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('reviewed')), findsNothing);
    final note = find.byKey(const ValueKey('review-note'));
    expect(tester.widget<TextField>(note).controller!.text, '');
  });

  testWidgets('a round review plays its first-person clip under the replay', (
    tester,
  ) async {
    final json = stateJson();
    final m = (json['matches'] as List).first as Map<String, dynamic>;
    final f = (m['flagged_rounds'] as List).first as Map<String, dynamic>;
    f['clip'] = '/api/clip/m1/12615';
    tester.view.physicalSize = const Size(1600, 1200);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final players = <FakePlayer>[];
    final store = await loaded(tester, FakeCoach(state: json));
    await tester.pumpWidget(
      PlayerScope(
        player: () {
          final p = FakePlayer();
          players.add(p);
          return p;
        },
        child: host(
          MatchScreen(store: store, match: store.state!.matches.first, tab: 2),
        ),
      ),
    );
    await tester.pump();
    await tester.tap(find.text('lost opening duel'));
    await tester.pumpAndSettle();
    final clip = tester.widget<RoundClip>(find.byType(RoundClip));
    expect(clip.uri.toString(), 'http://pc:8765/api/clip/m1/12615');
    expect(clip.headers, isNotEmpty);
    expect(players, hasLength(1));
  });

  testWidgets('a round without a clip says why and records it on a tap', (
    tester,
  ) async {
    final json = stateJson();
    final m = (json['matches'] as List).first as Map<String, dynamic>;
    final f = (m['flagged_rounds'] as List).first as Map<String, dynamic>;
    f['clip_status'] = 'Gave up after 3 failed recordings.';
    tester.view.physicalSize = const Size(1600, 1200);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final coach = FakeCoach(state: json);
    final store = await loaded(tester, coach);
    await tester.pumpWidget(
      PlayerScope(
        player: FakePlayer.new,
        child: host(
          MatchScreen(store: store, match: store.state!.matches.first, tab: 2),
        ),
      ),
    );
    await tester.pump();
    await tester.tap(find.text('lost opening duel'));
    await tester.pumpAndSettle();
    expect(find.text('Gave up after 3 failed recordings.'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('clip-record-now')));
    await tester.pumpAndSettle();
    expect(coach.posts.last.$1, 'clip_now');
    expect(coach.posts.last.$2, {'match': store.state!.matches.first.id});
  });

  testWidgets('the recording shows its step, survives leaving the round and '
      'turns into the clip when done', (tester) async {
    final json = stateJson();
    final m = (json['matches'] as List).first as Map<String, dynamic>;
    final f = (m['flagged_rounds'] as List).first as Map<String, dynamic>;
    f['clip_status'] = 'Waiting for the next background pass';
    tester.view.physicalSize = const Size(1600, 1200);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final coach = FakeCoach(state: json);
    final store = await loaded(tester, coach);
    await tester.pumpWidget(
      PlayerScope(
        player: FakePlayer.new,
        child: host(
          MatchScreen(store: store, match: store.state!.matches.first, tab: 2),
        ),
      ),
    );
    await tester.pump();
    await tester.tap(find.text('lost opening duel'));
    await tester.pumpAndSettle();
    bool enabled() => tester
        .widget<TextButton>(find.byKey(const ValueKey('clip-record-now')))
        .enabled;
    expect(enabled(), isTrue);

    // the coach starts: the click refreshes, the bar and the stage show at once
    f['clip_progress'] = {
      'label': 'Starting the hidden CS2, waiting for its window, 12 s',
      'done': 0,
      'total': 8,
    };
    await tester.tap(find.byKey(const ValueKey('clip-record-now')));
    await tester.pumpAndSettle();
    expect(coach.posts.last.$1, 'clip_now');
    expect(
      find.textContaining('Step 0 of 8: Starting the hidden CS2'),
      findsOne,
    );
    expect(enabled(), isFalse);

    // out of the round and back in: still the coach's progress, button grey
    await tester.pageBack();
    await tester.pumpAndSettle();
    await tester.tap(find.text('lost opening duel'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Step 0 of 8'), findsOne);
    expect(enabled(), isFalse);

    // a later poll: the next step, then the clip is there and plays
    f['clip_progress'] = {
      'label': 'Recording clip 1 of 1',
      'done': 3,
      'total': 8,
    };
    await store.refresh();
    await tester.pumpAndSettle();
    expect(find.text('Step 3 of 8: Recording clip 1 of 1'), findsOneWidget);
    f
      ..remove('clip_progress')
      ..remove('clip_status')
      ..['clip'] = '/api/clip/m1/12615';
    await store.refresh();
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('clip-record-now')), findsNothing);
    expect(
      find.descendant(
        of: find.byType(RoundClip),
        matching: find.byKey(const ValueKey('clip-rate')),
      ),
      findsOneWidget,
    );
  });

  testWidgets('a bare match report', (tester) async {
    final coach = FakeCoach(
      state: stateJson(
        matches: [
          {'_id': 'x', 'map': 'de_nuke'},
        ],
      ),
    );
    await pumpScreen(tester, coach, MatchesScreen.new);
    await tester.tap(find.byType(ListTile));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Rounds'));
    await tester.pumpAndSettle();
    expect(find.text('No round stood out.'), findsOneWidget);
    expect(find.textContaining('Where you died'), findsNothing);
  });
}
