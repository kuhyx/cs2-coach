import 'package:cs2_coach/screens/week_card.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_coach.dart';
import '../support/fixtures.dart';
import '../support/harness.dart';

void main() {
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
        {'match': 'old', 'tick': 1, 'date': '2026-12-14', 'seconds': 900},
        {'match': 'm1', 'tick': 1, 'date': '2026-12-15', 'seconds': 900},
        {'match': 'm1', 'tick': 2, 'date': '2026-12-16', 'seconds': 900},
      ];
    (json['matches'] as List).add({
      '_id': 'm0',
      '_date': '2026-12-14',
      'map': 'de_dust2',
      'flagged_rounds': <Object>[],
    });
    await pumpScreen(tester, FakeCoach(state: json), WeekCard.new);
    expect(find.text('Drill week'), findsOneWidget);
    expect(find.textContaining('Cycle 1 · week 1'), findsOneWidget);
    expect(find.text('Drills 0.5/6 h'), findsOneWidget);
    expect(find.text('Review 0.5/1 h ⓘ'), findsOneWidget);
    expect(find.text('Games 0/3 h ⓘ'), findsOneWidget); // no cap in the plan
    final capped = stateJson();
    (capped['plan'] as Map<String, dynamic>)['games_h_until_gates'] = 1;
    await pumpScreen(tester, FakeCoach(state: capped), WeekCard.new);
    // the 2 h the open gates cut from games go to drills
    expect(find.text('Drills 0/8 h'), findsOneWidget);
    expect(find.text('Games 0/1 h ⓘ'), findsOneWidget);

    await tester.tap(find.byKey(const ValueKey('week-Review')));
    await tester.pumpAndSettle();
    expect(find.text(reviewHow), findsOneWidget);
    await tester.tapAt(const Offset(10, 10));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('week-Games')));
    await tester.pumpAndSettle();
    expect(find.text(gamesHow), findsOneWidget);
    await tester.tapAt(const Offset(10, 10));
    await tester.pumpAndSettle();

    // the newest match with a round left opens on its Rounds tab
    await tester.tap(find.text('Review (1 left)'));
    await tester.pumpAndSettle();
    expect(find.text('Rounds to review'), findsOneWidget);
    expect(find.text('lost opening duel'), findsOneWidget);
  });

  testWidgets('every flagged round reviewed: no Review button', (tester) async {
    final json = stateJson()
      ..['match_reviews'] = [
        {'match': 'm1', 'tick': 12615, 'date': '2026-12-16', 'seconds': 60},
      ];
    await pumpScreen(tester, FakeCoach(state: json), WeekCard.new);
    expect(find.byKey(const ValueKey('review-next')), findsNothing);
  });
}
