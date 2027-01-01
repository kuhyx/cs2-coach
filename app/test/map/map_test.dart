import 'dart:ui' as ui;

import 'package:cs2_coach/data/overview.dart';
import 'package:cs2_coach/data/replay.dart';
import 'package:cs2_coach/map/map_painter.dart';
import 'package:cs2_coach/map/match_map.dart';
import 'package:cs2_coach/map/replay_view.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:design_system/design_system.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_coach.dart';

const _ov = Overview(-3230, 1713, 5, lowerBelow: -495);

Widget _app(Widget child) => MaterialApp(home: Scaffold(body: child));

void _paintAll(Replay r, {bool names = true}) {
  final recorder = ui.PictureRecorder();
  final canvas = Canvas(recorder);
  for (final round in r.rounds) {
    for (var t = 0.0; t <= 25; t += 0.5) {
      for (final lower in [false, true]) {
        MapPainter(
          replay: r,
          round: round,
          t: t,
          overview: _ov,
          lower: lower,
          names: names,
        ).paint(canvas, const Size(512, 512));
      }
    }
  }
  recorder.endRecording().dispose();
}

void main() {
  test('the painter draws every moment of every round', () {
    final r = Replay.fromJson(replayJson());
    _paintAll(r);
    _paintAll(r, names: false);
    final odd = Replay.fromJson({
      'player': 'me',
      'rounds': [
        {
          'teams': {'me': 'CT'},
          'pos': {
            'me': [
              [0, 0, 0, 0, 30],
            ],
          },
          'nades': [
            {
              't': 0,
              'kind': 'mystery',
              'by': 'me',
              'at': [0, 0],
            },
          ],
          'bomb': [
            {'t': 0, 'what': 'planted', 'at': null},
          ],
          'kills': [
            {
              't': 0,
              'killer': 'a',
              'victim': 'b',
              'k': null,
              'v': [0, 0],
            },
          ],
        },
      ],
    });
    _paintAll(odd);
    expect(sideColor('CT'), ctColor);
    expect(sideColor(null), tColor);
    final a = MapPainter(replay: r, round: r.rounds[0], t: 0, overview: _ov);
    expect(a.shouldRepaint(a), isFalse);
    for (final b in [
      MapPainter(replay: r, round: r.rounds[0], t: 1, overview: _ov),
      MapPainter(replay: r, round: r.rounds[1], t: 0, overview: _ov),
      MapPainter(
        replay: r,
        round: r.rounds[0],
        t: 0,
        overview: _ov,
        lower: true,
      ),
      MapPainter(
        replay: r,
        round: r.rounds[0],
        t: 0,
        overview: _ov,
        names: false,
      ),
      MapPainter(
        replay: r,
        round: r.rounds[0],
        t: 0,
        overview: const Overview(0, 0, 1),
      ),
    ]) {
      expect(b.shouldRepaint(a), isTrue);
    }
    final theme = ThemeData();
    final tl = TimelinePainter(r, r.rounds[0], theme);
    expect(tl.shouldRepaint(tl), isFalse);
    expect(TimelinePainter(r, r.rounds[1], theme).shouldRepaint(tl), isTrue);
  });

  test('clock', () {
    expect(clock(75.9), '1:15');
    expect(clock(5), '0:05');
  });

  testWidgets('the replay plays, scrubs, switches rounds and floors', (
    tester,
  ) async {
    final r = Replay.fromJson(replayJson());
    await tester.pumpWidget(
      _app(ReplayView(replay: r, overview: _ov, image: png, lowerImage: png)),
    );
    expect(find.text('0:00 / 0:03'), findsOneWidget);
    await tester.tap(find.byTooltip('Play'));
    await tester.pump();
    await tester.pump(const Duration(seconds: 1));
    expect(find.text('0:01 / 0:03'), findsOneWidget);
    await tester.tap(find.text('1×'));
    await tester.pump();
    await tester.pump(const Duration(seconds: 2));
    await tester.pump(const Duration(seconds: 2));
    expect(find.byTooltip('Play'), findsOneWidget);
    expect(find.text('0:03 / 0:03'), findsOneWidget);
    await tester.tap(find.byTooltip('Play'));
    await tester.pump();
    expect(find.text('0:00 / 0:03'), findsOneWidget);
    await tester.tap(find.byTooltip('Pause'));
    await tester.pump();
    await tester.tap(find.text('2×'));
    await tester.pump();
    await tester.tap(find.text('4×'));
    await tester.pump();
    expect(find.text('1×'), findsOneWidget);
    await tester.tap(find.textContaining('enemy › kuhy'));
    await tester.pump();
    expect(find.text('0:00 / 0:03'), findsOneWidget);
    await tester.drag(find.byType(Slider), const Offset(200, 0));
    await tester.pump();
    expect(find.text('0:00 / 0:03'), findsNothing);
    await tester.tap(find.byTooltip('Lower'));
    await tester.pump();
    await tester.tap(find.byTooltip('Upper'));
    await tester.tap(find.byTooltip('Names'));
    await tester.pump();
    await tester.tap(find.byTooltip('Names'));
    await tester.tap(find.byKey(const ValueKey('round-1')));
    await tester.pump();
    expect(find.text('0:00 / 0:01'), findsOneWidget);
    expect(find.textContaining('world'), findsNothing);
    await tester.tap(find.byTooltip('Play'));
    await tester.pump();
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('a flagged round opens paused before his death, noted', (
    tester,
  ) async {
    final json = replayJson();
    final round = (json['rounds'] as List).first as Map<String, dynamic>;
    round['len_s'] = 10;
    (round['kills'] as List).first['t'] = 8;
    final r = Replay.fromJson(json);
    await tester.pumpWidget(
      _app(
        ReplayView(
          replay: r,
          overview: _ov,
          image: png,
          note: 'lost opening duel, at TRamp',
        ),
      ),
    );
    expect(find.text('0:05 / 0:10'), findsOneWidget);
    expect(find.byTooltip('Play'), findsOneWidget);
    expect(find.text('lost opening duel, at TRamp · ☠ 0:08'), findsOneWidget);
    await tester.tap(find.byTooltip('Close'));
    await tester.pump();
    expect(find.textContaining('lost opening duel'), findsNothing);

    await tester.pumpWidget(
      _app(
        ReplayView(
          replay: r,
          overview: _ov,
          image: png,
          initialRound: 1,
          note: 'x',
          key: const ValueKey(2),
        ),
      ),
    );
    expect(find.text('0:00 / 0:01'), findsOneWidget);
    expect(find.text('x'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('round-0')));
    await tester.pump();
    expect(find.text('x'), findsNothing);
  });

  test('a flagged tick finds its round and moment', () {
    final json = replayJson();
    final rounds = (json['rounds'] as List).cast<Map<String, dynamic>>();
    expect(Replay.fromJson(json).locate(2, 0), (0, 1.5));
    expect(Replay.fromJson(json).locate(9, 0), (0, null));
    rounds[0]['tick0'] = 1000;
    rounds[1]['tick0'] = 2000;
    final r = Replay.fromJson(json);
    expect(r.locate(5, 1100), (0, 1.5));
    expect(r.locate(5, 1250), (0, 250 / 64));
    expect(r.locate(5, 2032), (1, 0.5));
  });

  testWidgets('a controller seeks the view and hears it play', (tester) async {
    final r = Replay.fromJson(replayJson());
    final c = ReplayController();
    addTearDown(c.dispose);
    var heard = 0;
    c.addListener(() => heard++);
    c.seek(1);
    expect(c.playing, isFalse);
    await tester.pumpWidget(
      _app(
        ReplayView(
          replay: r,
          overview: _ov,
          image: png,
          moment: 1,
          start: -1,
          controller: c,
        ),
      ),
    );
    expect(find.text('0:00 / 0:03'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('round-1')));
    await tester.pump();
    c.seek(1, speed: 0.25, play: true);
    await tester.pump();
    expect((c.playing, heard), (true, 1));
    expect(find.text('0:02 / 0:03'), findsOneWidget);
    expect(find.text('0.25×'), findsOneWidget);
    c.seek(-9);
    await tester.pump();
    expect((c.playing, heard), (false, 2));
    await tester.tap(find.byTooltip('Play'));
    await tester.pump();
    await tester.tap(find.byTooltip('Pause'));
    await tester.pump();
    expect(heard, 4);
    await tester.pumpWidget(const SizedBox());
    expect(c.playing, isFalse);
  });

  testWidgets('the bomb, his kill and his death are marked', (tester) async {
    final r = Replay.fromJson({
      'player': 'me',
      'rounds': [
        {
          'len_s': 30,
          'bomb': [
            {'t': 5, 'what': 'planted', 'at': null},
          ],
          'kills': [
            {'t': 6, 'killer': 'me', 'victim': 'a'},
            {'t': 8, 'killer': 'a', 'victim': 'me'},
          ],
        },
      ],
    });
    await tester.pumpWidget(
      _app(ReplayView(replay: r, overview: _ov, image: png)),
    );
    final dots = tester.widgetList<CircleAvatar>(
      find.descendant(
        of: find.byType(ActionChip),
        matching: find.byType(CircleAvatar),
      ),
    );
    const status = AppStatusColors.standard();
    expect(dots.map((d) => d.backgroundColor), [status.success, status.danger]);
    expect(tester.takeException(), isNull);
  });

  testWidgets('a replay without rounds or radar says so', (tester) async {
    await tester.pumpWidget(
      _app(ReplayView(replay: Replay.fromJson({}), overview: _ov, image: png)),
    );
    expect(find.text('Rounds: 0'), findsOneWidget);
    final zero = Replay.fromJson({
      'rounds': [
        {'len_s': 0},
      ],
    });
    await tester.pumpWidget(
      _app(ReplayView(replay: zero, overview: _ov, image: png)),
    );
    expect(find.byTooltip('Lower'), findsNothing);
  });

  testWidgets('the match map loads its data, or says why not', (tester) async {
    final coach = FakeCoach();
    final store = CoachStore(coach.api);
    await tester.pumpWidget(
      _app(MatchMap(store: store, id: 'm1', map: 'de_nuke', round: 2)),
    );
    expect(find.byType(AppProgress), findsOneWidget);
    await tester.pumpAndSettle();
    expect(find.byType(ReplayView), findsOneWidget);
    expect(find.byTooltip('Lower'), findsOneWidget);
    expect(find.text('0:00 / 0:01'), findsOneWidget);
    coach.failing.add('/api/radar/de_nuke_lower.png');
    await tester.pumpWidget(
      _app(
        MatchMap(
          key: const ValueKey(2),
          store: CoachStore(coach.api),
          id: 'm1',
          map: 'de_nuke',
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.byTooltip('Lower'), findsNothing);
    await tester.pumpWidget(
      _app(
        MatchMap(
          key: const ValueKey(3),
          store: store,
          id: 'm1',
          map: 'de_unknown',
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Radar'), findsOneWidget);
    coach.failing.add('/api/replay/m9');
    await tester.pumpWidget(
      _app(
        MatchMap(
          key: const ValueKey(4),
          store: store,
          id: 'm9',
          map: 'de_mirage',
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Replay'), findsOneWidget);
    coach.failing.clear();
    await tester.tap(find.text('Retry'));
    await tester.pumpAndSettle();
    expect(find.byType(ReplayView), findsOneWidget);
  });
}
