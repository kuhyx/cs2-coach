import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/data/weekhours.dart';
import 'package:cs2_coach/screens/week_card.dart';
import 'package:cs2_coach/ui/common.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_coach.dart';
import '../support/fixtures.dart';
import '../support/harness.dart';

void main() {
  testWidgets('a phone shows the whole of every cell', (tester) async {
    tester.view
      ..physicalSize = const Size(360, 800)
      ..devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await pumpScreen(tester, FakeCoach(state: stateJson()), WeekCard.new);
    for (final label in ['Drills', 'Games', 'Review']) {
      final cell = find.byKey(ValueKey('week-$label'));
      final text = find.descendant(
        of: cell,
        matching: find.textContaining('$label '),
      );
      expect(
        tester.getRect(cell).contains(tester.getBottomRight(text)),
        isTrue,
      );
      expect(
        tester.renderObject<RenderParagraph>(text).didExceedMaxLines,
        isFalse,
      );
    }
  });

  testWidgets('the week: drills, games and review hours, each explained', (
    tester,
  ) async {
    tester.view
      ..physicalSize = const Size(1200, 2400)
      ..devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final json = stateJson()
      // a match started from the lock is a game, not a drill
      ..['played'] = {
        '2026-12-15': {'dm': 30, 'match': 40},
      }
      ..['match_reviews'] = [
        {'match': 'old', 'tick': 1, 'date': '2026-12-13', 'seconds': 900},
        {'match': 'm1', 'tick': 1, 'date': '2026-12-15', 'seconds': 900},
        {'match': 'm1', 'tick': 2, 'date': '2026-12-16', 'seconds': 900},
      ];
    (json['matches'] as List).add({
      '_id': 'm0',
      '_date': '2026-12-13',
      'map': 'de_dust2',
      'flagged_rounds': <Object>[],
    });
    await pumpScreen(tester, FakeCoach(state: json), WeekCard.new);
    expect(find.text('Drill week'), findsOneWidget);
    expect(find.text('Cycle 1'), findsOneWidget);
    expect(find.text('Week 1'), findsOneWidget);
    expect(find.text('Drills 30m/6h'), findsOneWidget);
    expect(find.text('Review 30m/1h'), findsOneWidget);
    expect(find.text('Games 0m/3h'), findsOneWidget); // no cap in the plan
    expect(find.byIcon(Icons.edit), findsOneWidget); // the drill hours
    expect(find.byIcon(Icons.info_outline), findsNWidgets(2));
    final capped = stateJson();
    (capped['plan'] as Map<String, dynamic>)['games_h_until_gates'] = 1;
    await pumpScreen(tester, FakeCoach(state: capped), WeekCard.new);
    // the 2 h the open gates cut from games go to drills
    expect(find.text('Drills 0m/8h'), findsOneWidget);
    expect(find.text('Games 0m/1h'), findsOneWidget);
    // kuhy, 2026-12-21: last week's extra game minutes move in, as the lock
    // counts them (games_carry): 36 of the 60 min already played
    final carried = stateJson()
      ..['lock'] = [
        {'day': '2026-12-16', 'owed': 0, 'games_carry': 36},
      ];
    (carried['plan'] as Map<String, dynamic>)['games_h_until_gates'] = 1;
    await pumpScreen(tester, FakeCoach(state: carried), WeekCard.new);
    expect(find.text('Games 36m/1h'), findsOneWidget);
    // kuhy, 2026-12-19: "cap total time should ALWAYS be 10hrs, even if a day
    // in a week got done automatically": Monday 14, before the plan's Tuesday
    // start, counts as played, and the cap stays the week's 8 h
    final mid = stateJson();
    (mid['plan'] as Map<String, dynamic>)
      ..['games_h_until_gates'] = 1
      ..['day_minutes'] = [50, 25, 25, 25, 50, 90, 90];
    await pumpScreen(tester, FakeCoach(state: mid), WeekCard.new);
    final monday = dayMinutesOf(
      Plan.fromJson(mid['plan']! as Map<String, dynamic>),
      const [],
      '2026-12-14',
    )!;
    expect(find.text('Drills ${hm(monday)}/8h'), findsOneWidget);
    expect(find.text('Games 0m/1h'), findsOneWidget);

    await tester.tap(find.byKey(const ValueKey('week-Review')));
    await tester.pumpAndSettle();
    for (final (_, word, _, _) in reviewHow) {
      final row = find.byKey(ValueKey('how-$word'));
      expect(
        find.descendant(of: row, matching: find.text(word)),
        findsOneWidget,
      );
    }
    await tester.tapAt(const Offset(10, 10));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('week-Games')));
    await tester.pumpAndSettle();
    for (final (_, word, _, _) in gamesHow) {
      final row = find.byKey(ValueKey('how-$word'));
      expect(
        find.descendant(of: row, matching: find.text(word)),
        findsOneWidget,
      );
    }
    await tester.tapAt(const Offset(10, 10));
    await tester.pumpAndSettle();

    // the newest match with a round left opens on its Rounds tab
    await tester.tap(find.text('Review 1'));
    await tester.pumpAndSettle();
    expect(find.text('Review'), findsOneWidget);
    expect(find.text('lost opening duel'), findsOneWidget);
  });

  testWidgets('a tap on drills sets the week\'s hours, 0 the plan\'s', (
    tester,
  ) async {
    final coach = FakeCoach(state: stateJson());
    await pumpScreen(tester, coach, WeekCard.new);
    Future<void> enter(String? text) async {
      await tester.tap(find.byKey(const ValueKey('week-Drills')));
      await tester.pumpAndSettle();
      expect(find.textContaining('0 → Plan (6h)'), findsOneWidget);
      if (text == null) {
        await tester.tap(find.text('Cancel'));
      } else {
        await tester.enterText(find.byKey(const ValueKey('number')), text);
        await tester.tap(find.text('Save'));
      }
      await tester.pumpAndSettle();
    }

    await enter('9');
    await enter('0');
    await enter(null); // cancelled: nothing sent
    expect(
      [
        for (final (a, b) in coach.posts)
          if (a == 'settings') b,
      ],
      [
        {'week': '2026-12-14', 'week_drills_h': 9}, // the Monday
        {'week': '2026-12-14', 'week_drills_h': null},
      ],
    );
  });

  testWidgets('every flagged round reviewed: no Review button', (tester) async {
    final json = stateJson()
      ..['match_reviews'] = [
        {'match': 'm1', 'tick': 12615, 'date': '2026-12-16', 'seconds': 60},
      ];
    await pumpScreen(tester, FakeCoach(state: json), WeekCard.new);
    expect(find.byKey(const ValueKey('review-next')), findsNothing);
  });

  testWidgets('a round reviewed against a moved flag tick is still done', (
    tester,
  ) async {
    final json = stateJson()
      ..['match_reviews'] = [
        {'match': 'm1', 'tick': 12000, 'round': 2, 'date': '2026-12-16'},
      ];
    await pumpScreen(tester, FakeCoach(state: json), WeekCard.new);
    expect(find.byKey(const ValueKey('review-next')), findsNothing);
  });

  testWidgets('another round or match leaves it open', (tester) async {
    final json = stateJson()
      ..['match_reviews'] = [
        {'match': 'm1', 'tick': 12000, 'round': 3, 'date': '2026-12-16'},
        {'match': 'other', 'tick': 12615, 'round': 2, 'date': '2026-12-16'},
      ];
    await pumpScreen(tester, FakeCoach(state: json), WeekCard.new);
    expect(find.text('Review 1'), findsOneWidget);
  });
}
