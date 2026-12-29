import 'dart:math' as math;

import 'package:cs2_coach/data/callouts.dart';
import 'package:cs2_coach/screens/callouts_screen.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_coach.dart';
import '../support/fixtures.dart';
import '../support/harness.dart';

final _radar = find.byWidgetPredicate(
  (w) => w is CustomPaint && w.painter is CalloutPainter,
);

CalloutPainter _painter(WidgetTester tester) =>
    tester.widget<CustomPaint>(_radar).painter! as CalloutPainter;

/// Taps radar pixel ([x], [y]).
Future<void> _tapRadar(WidgetTester tester, double x, double y) async {
  final at = tester.getTopLeft(_radar);
  final size = tester.getSize(_radar);
  await tester.tapAt(
    at + Offset(x / 1024 * size.width, y / 1024 * size.height),
  );
  await tester.pumpAndSettle();
}

Future<void> _open(WidgetTester tester, FakeCoach coach) async {
  await pumpScreen(tester, coach, CalloutsScreen.new);
  await tester.pumpAndSettle();
  await tester.tap(find.text('Mirage'));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('the maps show the names known; a map opens its quiz', (
    tester,
  ) async {
    final coach = FakeCoach();
    await pumpScreen(tester, coach, CalloutsScreen.new);
    await tester.pumpAndSettle();
    expect(find.text('1 of 4 names known · 1 to repeat'), findsOneWidget);
    expect(find.text('0 of 29 names known'), findsOneWidget);
    await tester.tap(find.text('Mirage'));
    await tester.pumpAndSettle();
    expect(find.text('Mirage · 1 of 3 known'), findsOneWidget);
    expect(find.text('What is this called?'), findsOneWidget);
    expect(_painter(tester).polys, hasLength(1));
    final before = coach.gets.where((g) => g == '/api/callouts').length;
    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(coach.gets.where((g) => g == '/api/callouts').length, before + 1);
  });

  testWidgets("a paid day's quiz is a coming day's", (tester) async {
    // kuhy 2026-12-29: "dont allow me to do extra drill that day"
    final json = stateJson();
    final coach = FakeCoach(state: json);
    await _open(tester, coach);
    // the quiz's minutes pay the day: back on the maps, it is closed
    json['lock'] = [
      {'day': json['today'], 'owed': 0},
    ];
    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(find.textContaining('Done for today'), findsOneWidget);
    expect(find.text('Mirage'), findsNothing);
    await pumpScreen(
      tester,
      coach,
      (s) => CalloutsScreen(s, day: '2026-12-31', key: UniqueKey()),
    );
    await tester.pumpAndSettle();
    expect(find.text('Mirage'), findsOneWidget);
  });

  testWidgets('no maps yet, or the coach down: said so, with a retry', (
    tester,
  ) async {
    final coach = FakeCoach()..callouts = {'maps': <Object>[]};
    await pumpScreen(tester, coach, CalloutsScreen.new);
    await tester.pumpAndSettle();
    expect(find.text('No map names yet'), findsOneWidget);
    coach.failing.add('/api/callouts');
    await pumpScreen(tester, coach, (s) => CalloutsScreen(s, key: UniqueKey()));
    await tester.pumpAndSettle();
    expect(find.text('No map names'), findsOneWidget);
    coach.failing.clear();
    await tester.tap(find.text('Try again'));
    await tester.pumpAndSettle();
    expect(find.text('No map names yet'), findsOneWidget);
  });

  testWidgets('a new name: four choices, the answer saved and told', (
    tester,
  ) async {
    final coach = FakeCoach();
    await _open(tester, coach);
    await _tapRadar(tester, 200, 200); // a tap does nothing here
    expect(coach.posts, isEmpty);
    await tester.tap(find.widgetWithText(OutlinedButton, 'Palace'));
    await tester.pumpAndSettle();
    final (action, body) = coach.posts.last;
    expect(action, 'callout');
    expect(
      (body['map'], body['place'], body['right']),
      ('de_mirage', 'BombsiteA', false),
    );
    expect(body['at'], isA<double>());
    expect(body['uid'], isNotNull);
    expect(find.text('It was A Site'), findsOneWidget);
    await tester.tap(find.text('Next'));
    await tester.pumpAndSettle();
    // A Site was just asked: Palace, a name he knows, is a tap question
    expect(find.text('Tap Palace'), findsOneWidget);
    expect(_painter(tester).polys, isEmpty);
    await _tapRadar(tester, 750, 700);
    expect(coach.posts.last.$2['right'], isTrue);
    expect(find.text('Right: Palace'), findsOneWidget);
    expect(_painter(tester).polys, hasLength(1));
    expect(_painter(tester).tap, isNotNull);
    // not the app's amber: Anubis' radar is that color
    expect(_painter(tester).color, calloutColor);
    await _tapRadar(tester, 100, 900); // answered: ignored
    expect(coach.posts.where((p) => p.$1 == 'callout'), hasLength(2));
    // every answer is practice too: its time pays the lock
    expect(coach.posts.where((p) => p.$1 == 'phone'), hasLength(2));
  });

  testWidgets('the right choice; a tap far off is wrong', (tester) async {
    final coach = FakeCoach()..calloutQuiz = calloutQuizJson();
    await pumpScreen(
      tester,
      coach,
      (s) => CalloutQuizScreen(
        store: s,
        map: const CalloutMap('de_mirage', 3, 1, 0),
        rng: math.Random(3),
      ),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(OutlinedButton, 'A Site'));
    await tester.pumpAndSettle();
    expect(find.text('Right: A Site'), findsOneWidget);
    await tester.tap(find.text('Next'));
    await tester.pumpAndSettle();
    await _tapRadar(tester, 100, 900);
    expect(find.text('It was Palace'), findsOneWidget);
  });

  testWidgets('Polish: places by their Polish name, and the words alone', (
    tester,
  ) async {
    final quiz = calloutQuizJson(box: 1);
    const pl = ['Bomba A', 'Pałac', 'Przejście', 'Rynek'];
    final coach = FakeCoach()
      ..calloutQuiz = {
        ...quiz,
        'places': [
          for (final (i, p) in (quiz['places'] as List).indexed)
            {...p as Map<String, dynamic>, 'pl': pl[i]},
        ],
      };
    final seen = <String>{};
    for (var seed = 0; seed < 40; seed++) {
      await pumpScreen(
        tester,
        coach,
        (s) => CalloutQuizScreen(
          key: ValueKey(seed),
          store: s,
          map: const CalloutMap('de_mirage', 3, 1, 0),
          rng: math.Random(seed),
        ),
      );
      await tester.pumpAndSettle();
      for (final q in [
        'Tap A Site',
        'Tap Bomba A',
        'What is A Site in Polish?',
        'What is Bomba A in English?',
      ]) {
        if (find.text(q).evaluate().isEmpty || !seen.add(q)) continue;
        if (!q.startsWith('What')) continue;
        coach.posts.clear();
        await _tapRadar(tester, 200, 200); // no question about the place
        expect(coach.posts, isEmpty);
        final right = q.contains('Polish') ? 'Bomba A' : 'A Site';
        await tester.tap(find.widgetWithText(OutlinedButton, right));
        await tester.pumpAndSettle();
        expect(find.text('Right: A Site · Bomba A'), findsOneWidget);
        // practice, but the place keeps its box
        expect([for (final p in coach.posts) p.$1], ['phone']);
      }
    }
    expect(seen, hasLength(4));
  });

  testWidgets('a lower floor name is asked on the lower radar', (tester) async {
    final quiz = calloutQuizJson();
    final coach = FakeCoach()
      ..calloutQuiz = {
        ...quiz,
        'places': (quiz['places'] as List).reversed.toList(),
      };
    await _open(tester, coach);
    expect(find.text('Tap Underpass'), findsOneWidget);
    expect(coach.gets, contains('/api/radar/de_mirage_lower.png'));
    await _tapRadar(tester, 480, 420);
    expect(find.text('Right: Underpass'), findsOneWidget);
  });

  testWidgets('no lower radar: its names are left out', (tester) async {
    final quiz = calloutQuizJson();
    final coach = FakeCoach()
      ..calloutQuiz = {
        ...quiz,
        'places': (quiz['places'] as List).reversed.toList(),
      }
      ..failing.add('/api/radar/de_mirage_lower.png');
    await _open(tester, coach);
    expect(find.text('Tap Palace'), findsOneWidget);
    expect(find.text('Mirage · 1 of 2 known'), findsOneWidget);
  });

  testWidgets('a failed save or reload is shown; a failed load retried', (
    tester,
  ) async {
    final coach = FakeCoach()..postReplies['callout'] = (400, {'error': 'x'});
    await _open(tester, coach);
    await tester.tap(find.widgetWithText(OutlinedButton, 'A Site'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Not saved'), findsOneWidget);
    await settle(tester);
    coach.failing.add('/api/callouts/de_mirage');
    await tester.tap(find.text('Next'));
    await tester.pumpAndSettle();
    expect(find.text('Right: A Site'), findsOneWidget);
    await settle(tester);
    await tester.pageBack();
    await tester.pumpAndSettle();
    await tester.tap(find.text('Mirage'));
    await tester.pumpAndSettle();
    expect(find.text('No map names'), findsOneWidget);
    coach.failing.clear();
    await tester.tap(find.text('Try again'));
    await tester.pumpAndSettle();
    expect(find.text('What is this called?'), findsOneWidget);
  });

  testWidgets('a map without outlines says so', (tester) async {
    final coach = FakeCoach()
      ..calloutQuiz = {'map': 'de_mirage', 'places': <Object>[]};
    await _open(tester, coach);
    expect(find.text('No names on this map'), findsOneWidget);
  });

  test('the painter repaints on a new place or tap only', () {
    const a = CalloutPainter([], null, Color(0xFF000000));
    expect(
      a.shouldRepaint(const CalloutPainter([], null, Color(0xFF000000))),
      isFalse,
    );
    expect(
      a.shouldRepaint(const CalloutPainter([], (1, 1), Color(0xFF000000))),
      isTrue,
    );
  });
}
