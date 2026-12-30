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

/// Wednesday 16 and Friday 18 paid by the bank, 55 drill minutes left.
Map<String, dynamic> _paid() => stateJson()
  ..['lock'] = [
    {
      'day': '2026-12-16',
      'asks': 42,
      'minutes': 0,
      'owed': 0,
      'drills_left': 55,
    },
    {'day': '2026-12-17', 'owed': 12, 'drills_left': 55},
    {'day': '2026-12-18', 'owed': 0, 'drills_left': 43},
    {'day': '2026-12-19', 'owed': 130, 'drills_left': 43},
    {'day': '2026-12-20', 'owed': 130, 'drills_left': 20},
  ];

void main() {
  testWidgets('a paid day says what paid it; the days ahead add up', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(1000, 3000);
    addTearDown(tester.view.reset);
    await pumpScreen(tester, FakeCoach(state: _paid()), TodayScreen.new);
    expect(find.text('Done'), findsOneWidget);
    expect(find.text('Banked 42m'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('ahead')));
    await tester.pumpAndSettle();
    expect(find.text('Ahead 55m'), findsOneWidget);
    expect(find.textContaining(': paid'), findsOneWidget);
    expect(find.byTooltip('Play Fri 18 Dec'), findsOneWidget);
    final minutes = [
      for (final day in ['17', '18', '19', '20'])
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
    expect(minutes, [10, 10, 35]); // Friday has none; the last takes the rest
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
