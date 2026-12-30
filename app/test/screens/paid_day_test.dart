// kuhy, 2026-12-30: "Today's drill says "Done for today nothing left to play"
// but ... 38 minutes thursday + 76 friday + 124 saturday + 85 minutes sunday
// thats 323 minutes ... but 8.6 - 1.9 is 6.7 (!!!)": a day the lock's bank
// paid says so, and the week card and the days ahead read one count.
import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/screens/today_screen.dart';
import 'package:cs2_coach/screens/week_card.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_coach.dart';
import '../support/fixtures.dart';
import '../support/harness.dart';

/// Wednesday 16 and Friday 18 paid by the bank, [left] drill minutes left.
Map<String, dynamic> _paid([int left = 55]) => stateJson()
  ..['lock'] = [
    {
      'day': '2026-12-16',
      'asks': 42,
      'minutes': 0,
      'owed': 0,
      'drills_left': left,
    },
    {'day': '2026-12-17', 'owed': 12, 'drills_left': 55},
    {'day': '2026-12-18', 'owed': 0, 'drills_left': 43},
    {'day': '2026-12-19', 'owed': 130, 'drills_left': 43},
    {'day': '2026-12-20', 'owed': 130, 'drills_left': 20},
  ];

void main() {
  /// The minutes of each day in the sheet, with [left] in the week.
  Future<List<int>> ahead(WidgetTester tester, int left) async {
    tester.view.physicalSize = const Size(1000, 3000);
    addTearDown(tester.view.reset);
    await pumpScreen(tester, FakeCoach(state: _paid(left)), TodayScreen.new);
    expect(find.text('Done'), findsOneWidget);
    expect(find.text('Banked 42m'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('ahead')));
    await tester.pumpAndSettle();
    expect(find.text('Ahead ${left}m'), findsOneWidget);
    return [
      for (final day in ['15', '16', '17', '18', '19', '20'])
        for (final text in tester.widgetList<Text>(
          find.descendant(
            of: find.byWidgetPredicate(
              (w) => switch (w.key) {
                ValueKey<String>(:final value) => value.startsWith(
                  'ahead-2026-12-$day',
                ),
                _ => false,
              },
            ),
            matching: find.byType(Text),
          ),
        ))
          if (RegExp(r'(\d+)′').firstMatch(text.data!) case final m?)
            int.parse(m[1]!),
    ];
  }

  // kuhy, 2026-12-30: "sunday ... 77' minutes of rule deathmatch (why? ...)":
  // the drills not done on the days before are their own, not Sunday's
  testWidgets('a paid day says what paid it; the days ahead add up', (
    tester,
  ) async {
    expect(await ahead(tester, 45), [10, 5, 10, 10, 10]); // Friday has none
    expect(find.textContaining(': paid'), findsOneWidget);
    expect(find.byTooltip('Play Fri 18 Dec'), findsNothing); // paid: no start
    expect(find.byTooltip('Phone Fri 18 Dec'), findsNothing);
    final sheet = find.byType(SingleChildScrollView).last;
    Finder row(String text) =>
        find.descendant(of: sheet, matching: find.text(text));
    expect(row('Drill strafe 10′ missed'), findsOneWidget); // Tuesday
    expect(row('Drill nades 5′'), findsOneWidget); // today: not over yet
  });

  // kuhy, 2026-12-30: "wth is with those missed drills on tuesday and
  // wednesday, WHY WERE THEY NOT SHOWN AS TO BE DONE TODAY"
  testWidgets('a paid today starts the drills the week still wants', (
    tester,
  ) async {
    final coach = FakeCoach(state: _paid(45));
    await pumpScreen(tester, coach, TodayScreen.new);
    expect(find.text('Done'), findsOneWidget);
    expect(find.text('Drill nades 5′'), findsOneWidget);
    await tester.tap(find.text('Drill strafe 10′ missed'));
    await tester.pumpAndSettle();
    expect(coach.posts.last.$1, contains('start'));
    expect(coach.posts.last.$2, {'drill': 'strafe'}); // for today
  });

  // kuhy, 2026-12-30: "NOTHING got granted seemingly (I do not see n minutes
  // played)", after 13 of a missed drill's 38 minutes
  testWidgets('a missed drill says what was played of it', (tester) async {
    final state = _paid(41)
      ..['played'] = {
        '2026-12-16': {'strafe': 4},
      };
    await pumpScreen(tester, FakeCoach(state: state), TodayScreen.new);
    expect(find.text('Drill strafe 6′ missed (4′ played)'), findsOneWidget);
    expect(find.text('Drill nades 5′'), findsOneWidget); // none of it played
  });

  testWidgets('the sheet starts them too, and closes', (tester) async {
    final coach = FakeCoach(state: _paid(45));
    await pumpScreen(tester, coach, TodayScreen.new);
    await tester.tap(find.byKey(const ValueKey('ahead')));
    await tester.pumpAndSettle();
    const chip = ValueKey('ahead-2026-12-15-missed');
    await tester.tap(find.byKey(chip));
    await tester.pumpAndSettle();
    expect(coach.posts.last.$2, {'drill': 'strafe'});
    expect(find.text('Starting Drill strafe'), findsOneWidget);
    expect(find.byKey(chip), findsNothing);
  });

  testWidgets('a paid today with nothing missed offers nothing', (
    tester,
  ) async {
    await pumpScreen(tester, FakeCoach(state: _paid(30)), TodayScreen.new);
    expect(find.text('Done'), findsOneWidget);
    expect(find.byTooltip('Start'), findsNothing);
  });

  testWidgets('a paid day to come shows what the week still wants of it', (
    tester,
  ) async {
    expect(await ahead(tester, 55), [10, 10, 10, 5, 10, 10]);
    expect(find.textContaining(': paid'), findsNothing);
    expect(find.text('Drill strafe 5′'), findsOneWidget); // Friday
    expect(find.byTooltip('Play Fri 18 Dec'), findsOneWidget);
  });

  testWidgets('the week card leaves exactly what the days ahead ask', (
    tester,
  ) async {
    await pumpScreen(tester, FakeCoach(state: _paid()), WeekCard.new);
    expect(find.text('Drills 5h 5m/6h'), findsOneWidget); // 55 minutes left
    await tester.tap(find.byKey(const ValueKey('week-Drills')));
    await tester.pumpAndSettle();
    expect(find.textContaining('Banked 5h 5m'), findsOneWidget);
  });

  test('the minutes the bank pays of today, once it owes nothing', () {
    int bank(Map<String, Object> row) => CoachState.fromJson(
      stateJson()
        ..['lock'] = [
          {'day': '2026-12-16', ...row},
        ],
    ).bankPaid;
    expect(bank({'asks': 42, 'minutes': 20, 'owed': 0}), 22);
    expect(bank({'asks': 42, 'minutes': 50, 'owed': 0}), 0); // he played it
    expect(bank({'asks': 42, 'minutes': 20, 'owed': 5}), 0); // not paid yet
    expect(CoachState.fromJson(stateJson()).bankPaid, 0); // no lock to ask
  });
}
