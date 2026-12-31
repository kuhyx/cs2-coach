import 'dart:math' as math;

import 'package:cs2_coach/phone/drills.dart';
import 'package:cs2_coach/phone/lineups_view.dart';
import 'package:cs2_coach/phone/phone_run.dart';
import 'package:cs2_coach/phone/phone_screen.dart';
import 'package:cs2_coach/phone/quiz_view.dart';
import 'package:cs2_coach/phone/strafe_view.dart';
import 'package:cs2_coach/screens/callouts_screen.dart';
import 'package:cs2_coach/screens/today_screen.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:design_system/design_system.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_coach.dart';
import '../support/fixtures.dart';
import '../support/harness.dart';

/// The phone answers the coach got: drill and right.
List<(Object?, Object?)> _answers(FakeCoach coach) => [
  for (final (action, body) in coach.posts)
    if (action == 'phone') (body['drill'], body['right']),
];

/// Shows [screen] of a go at [drill].
Future<CoachStore> _open(
  WidgetTester tester,
  FakeCoach coach,
  PhoneDrill drill,
  Widget Function(PhoneRun run) screen, {
  String? day,
}) async {
  late final PhoneRun run;
  var made = false;
  final store = await pumpScreen(tester, coach, (s) {
    if (!made) run = PhoneRun(s, drill, day: day);
    made = true;
    return screen(run);
  });
  await tester.pumpAndSettle();
  return store;
}

/// Taps the radar at ([x], [y]) of its 1024 px.
Future<void> _tapMap(WidgetTester tester, double x, double y) async {
  final box = tester.getRect(find.byType(Image));
  await tester.tapAt(box.topLeft + Offset(x, y) * (box.width / 1024));
  await tester.pump();
}

void main() {
  testWidgets('economy: a miss says why, a right answer goes on by itself', (
    tester,
  ) async {
    final coach = FakeCoach();
    await _open(
      tester,
      coach,
      PhoneDrill.economy,
      (run) => PhoneQuizScreen(run, rng: math.Random(3)),
      day: '2026-12-30',
    );
    ChoiceGrid grid() => tester.widget(find.byType(ChoiceGrid));
    // the grid tells the right one only after an answer: answer until both seen
    for (
      var i = 0;
      i < 40 && _answers(coach).map((a) => a.$2).toSet().length < 2;
      i++
    ) {
      final before = grid().choices;
      grid().onPick(i % grid().choices.length);
      grid().onPick(1); // a second tap on the same question does nothing
      await tester.pump();
      if (grid().picked != grid().right) {
        await tester.tap(find.text('Next'));
        await tester.pump();
      } else {
        expect(find.text('Next'), findsNothing);
        await tester.pump(rightFor);
        await tester.pump();
      }
      expect(grid().picked, isNull);
      expect(before, isNotEmpty);
    }
    expect(_answers(coach).toSet(), {
      ('phone_economy', true),
      ('phone_economy', false),
    });
    expect(coach.posts.last.$2['for'], '2026-12-30');
    await settle(tester);
  });

  testWidgets('damage: without the guns it says so, then tries again', (
    tester,
  ) async {
    final coach = FakeCoach();
    final facts = coach.gameFacts;
    coach.gameFacts = {'guns': <Object?>[]};
    await _open(
      tester,
      coach,
      PhoneDrill.damage,
      (run) => PhoneQuizScreen(run),
    );
    expect(find.textContaining('Guns: 0'), findsOneWidget);
    coach.failing.add('/api/gamefacts');
    await tester.tap(find.text('Retry'));
    await tester.pumpAndSettle();
    expect(find.text('Offline'), findsOneWidget);
    coach.failing.clear();
    coach.gameFacts = facts;
    await tester.tap(find.text('Retry'));
    await tester.pumpAndSettle();
    expect(find.byType(ChoiceGrid), findsOneWidget);
  });

  testWidgets('lineups: the place, then the throw, right and wrong', (
    tester,
  ) async {
    // Mirage has one floor
    final coach = FakeCoach()..failing.add('/api/radar/de_mirage_lower.png');
    final store = await _open(
      tester,
      coach,
      PhoneDrill.smokes,
      (run) => LineupsScreen(run, rng: math.Random(1)),
    );
    ChoiceGrid grid() => tester.widget(find.byType(ChoiceGrid));
    expect(find.text('T: Window Smoke'), findsOneWidget);
    await _tapMap(tester, 20, 1000); // no dot there
    expect(find.text('Stand?'), findsOneWidget);
    await _tapMap(tester, 900, 300);
    expect(find.text('✓'), findsOneWidget);
    await _tapMap(tester, 300, 200); // told already
    await tester.pump(rightFor);
    expect(find.text('Throw?'), findsOneWidget);
    grid().onPick(grid().choices.indexOf('jumpthrow'));
    grid().onPick(0);
    await tester.pump(rightFor);
    await tester.pump();
    expect(store.phoneCards.box('m1'), 1);
    // the next one wrong in both
    expect(find.text('T: Window Smoke'), findsOneWidget); // m2, from mid
    await _tapMap(tester, 300, 200);
    expect(find.text('Here'), findsOneWidget);
    await tester.tap(find.text('Next'));
    await tester.pump();
    final how = grid().choices.indexOf('stand still, left click');
    grid().onPick((how + 1) % 4);
    await tester.pump();
    await tester.tap(find.text('Next'));
    await tester.pump();
    expect(store.phoneCards.box('m2'), 0);
    expect(_answers(coach).map((a) => a.$2), [true, true, false, false]);
    await settle(tester);
  });

  testWidgets('lineups: known ones have no dots, the same throw is right too', (
    tester,
  ) async {
    final coach = FakeCoach();
    late CoachStore kept;
    await _open(tester, coach, PhoneDrill.smokes, (run) {
      kept = run.store;
      for (final id in ['m1', 'm2', 'm3', 'm4']) {
        if (kept.phoneCards.box(id) == 0) {
          kept.phoneCards.score(id, id == 'm1' ? 0 : 1e9, right: true);
        }
      }
      return LineupsScreen(run, rng: math.Random(1));
    });
    await _tapMap(tester, 700, 500); // m2's place: it lands where m1 does
    expect(find.text('✓'), findsOneWidget);
    expect(find.text('Window Smoke From Mid'), findsOneWidget);
    await settle(tester);
    await tester.tap(find.byKey(const ValueKey('map')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Nuke'));
    await tester.pumpAndSettle();
    expect(find.textContaining('↑'), findsOneWidget);
    await _tapMap(tester, 500, 500);
    expect(find.text('✓'), findsOneWidget);
    await settle(tester);
  });

  testWidgets('lineups: none yet', (tester) async {
    final coach = FakeCoach()..lineups = {'maps': <String, Object?>{}};
    await _open(tester, coach, PhoneDrill.flashes, (run) => LineupsScreen(run));
    expect(find.textContaining('Lineups: 0'), findsOneWidget);
    await tester.tap(find.text('Retry'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Lineups: 0'), findsOneWidget);
  });

  testWidgets('strafe: the pads run, stop and shoot', (tester) async {
    var now = 0.0;
    final coach = FakeCoach();
    await _open(
      tester,
      coach,
      PhoneDrill.strafe,
      (run) => StrafeScreen(run, clock: () => now),
    );
    Future<TestGesture> down(String pad) =>
        tester.startGesture(tester.getCenter(find.byKey(ValueKey('pad-$pad'))));
    Future<void> tap(String pad) async => (await down(pad)).up();
    await tap('FIRE'); // no run yet: no answer
    expect(_answers(coach), isEmpty);
    final d = await down('D');
    now = 1;
    await tester.pump(const Duration(milliseconds: 16));
    await d.up();
    final a = await down('A');
    now = 1.1;
    await tap('FIRE');
    await a.up();
    await tester.pump();
    expect(find.textContaining('STOPPED'), findsOneWidget);
    final again = await down('A');
    now = 2.5;
    await tester.pump(const Duration(milliseconds: 16));
    await tap('FIRE');
    await again.up();
    now = 9;
    await tester.pumpAndSettle(); // he stands: the clock stops
    expect(find.textContaining('MOVING'), findsOneWidget);
    expect(_answers(coach).map((a) => a.$2), [true, false]);
    await settle(tester);
  });

  testWidgets('the list opens each drill', (tester) async {
    final coach = FakeCoach();
    final store = await pumpScreen(tester, coach, PhoneButton.new);
    store.phoneDay.add('phone_damage', epochNow(), 0, right: true);
    for (var i = 1; i < 5; i++) {
      store.phoneDay.add('phone_damage', epochNow() + i * 20, 20, right: true);
    }
    await tester.tap(find.byKey(const ValueKey('phone-drills')));
    await tester.pumpAndSettle();
    expect(find.text('1′ today'), findsOneWidget);
    for (final d in PhoneDrill.values) {
      await tester.tap(find.byKey(ValueKey('phone-${d.id}')));
      await tester.pumpAndSettle();
      expect(
        find.byWidgetPredicate((w) => w is AppPage && w.name == d.title),
        findsOneWidget,
      );
      expect(find.textContaining('′ today'), findsOneWidget);
      if (d == PhoneDrill.strafe) {
        // the phone's own clock, and a touch the system takes away
        final pad = tester.getCenter(find.byKey(const ValueKey('pad-D')));
        final g = await tester.startGesture(pad);
        await tester.pump(const Duration(milliseconds: 16));
        await g.cancel();
        await tester.pump(const Duration(milliseconds: 16));
      }
      await tester.binding.handlePopRoute();
      await tester.pumpAndSettle();
    }
  });

  testWidgets('an answer the coach refuses is said', (tester) async {
    final coach = FakeCoach()..failing.add('/api/phone');
    await _open(tester, coach, PhoneDrill.economy, PhoneQuizScreen.new);
    await tester.tap(
      find
          .descendant(
            of: find.byType(ChoiceGrid),
            matching: find.byType(AppCard),
          )
          .first,
    );
    await tester.pumpAndSettle();
    expect(find.textContaining('Not saved'), findsOneWidget);
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets("Today's drill plays here, a coming day's too", (tester) async {
    tester.view.physicalSize = const Size(3000, 6000);
    addTearDown(tester.view.reset);
    final json = stateJson();
    (json['plan'] as Map)['drills'] = [drillJson('strafe')];
    final coach = FakeCoach(state: json);
    await pumpScreen(tester, coach, TodayScreen.new);
    await tester.tap(find.byKey(const ValueKey('phone-start-strafe')));
    await tester.pumpAndSettle();
    expect(find.byType(StrafeScreen), findsOneWidget);
    await tester.binding.handlePopRoute();
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('phone-start-dm')), findsNothing);
    await tester.tap(find.byKey(const ValueKey('ahead')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Here').first);
    await tester.pumpAndSettle();
    final screen = tester.widget<StrafeScreen>(find.byType(StrafeScreen));
    expect(screen.run.day, startsWith('2026-12-'));
    await tester.binding.handlePopRoute();
    await settle(tester);
  });

  testWidgets("a drill that needs the game offers the phone's own", (
    tester,
  ) async {
    final json = stateJson();
    (json['plan'] as Map)['drills'] = [drillJson('xhair')];
    final coach = FakeCoach(state: json);
    await pumpScreen(tester, coach, TodayScreen.new);
    await tester.tap(find.byKey(const ValueKey('phone-start-xhair')));
    await tester.pumpAndSettle();
    for (final d in PhoneDrill.values) {
      expect(
        find.byKey(ValueKey('phone-${d.id}')),
        PhoneDrill.own.contains(d) ? findsOneWidget : findsNothing,
      );
    }
    await tester.tap(find.text('Economy'));
    await tester.pumpAndSettle();
    expect(find.byType(PhoneQuizScreen), findsOneWidget);
    await tester.binding.handlePopRoute();
    await settle(tester);
  });

  testWidgets("a paid day's phone drills are a coming day's", (tester) async {
    tester.view.physicalSize = const Size(3000, 6000);
    addTearDown(tester.view.reset);
    final json = stateJson();
    (json['plan'] as Map)['drills'] = [drillJson('xhair')];
    json['lock'] = [
      {'day': json['today'], 'owed': 0},
    ];
    final coach = FakeCoach(state: json);
    final store = await pumpScreen(tester, coach, TodayScreen.new);
    await tester.tap(find.byKey(const ValueKey('ahead')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Here').first);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Callouts'));
    await tester.pumpAndSettle();
    final names = tester.widget<CalloutsScreen>(find.byType(CalloutsScreen));
    expect(names.day, startsWith('2026-12-'));
    await tester.binding.handlePopRoute();
    await tester.pumpAndSettle();
    expect(find.text('Economy'), findsOneWidget);
    // the list for today itself is closed
    await tester.pumpWidget(
      MaterialApp(key: UniqueKey(), home: PhoneScreen(store)),
    );
    await tester.pumpAndSettle();
    expect(find.text('Done'), findsOneWidget);
    expect(find.text('Economy'), findsNothing);
    await settle(tester);
  });
}
