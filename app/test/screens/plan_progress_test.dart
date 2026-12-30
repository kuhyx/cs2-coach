import 'package:cs2_coach/screens/plan_screen.dart';
import 'package:cs2_coach/screens/progress_screen.dart';
import 'package:cs2_coach/screens/today_screen.dart';
import 'package:fl_chart/fl_chart.dart';
import 'package:design_system/design_system.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_coach.dart';
import '../support/fixtures.dart';
import '../support/harness.dart';

Map<String, dynamic> _match(int i, num adr) => {
  '_id': 'm$i',
  '_date': '2026-12-${(i + 1).toString().padLeft(2, '0')}',
  'map': 'de_nuke',
  'adr': adr,
  'moving_first_shots_pct': 10,
};

void main() {
  testWidgets('the plan shows phases, weeks, gates; the start moves', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(1000, 3000);
    addTearDown(tester.view.reset);
    final coach = FakeCoach();
    await pumpScreen(tester, coach, PlanScreen.new);
    expect(find.text('M1-3 Base 9-11k'), findsOneWidget);
    expect(find.text('Milestones: 9k · 11k · 15k'), findsOneWidget);
    expect(find.text('3 Game'), findsOneWidget);
    expect(find.text('Gate ×2'), findsOneWidget);
    expect(
      // last, then best, each behind its icon
      find.textContaining('30\uFFFC30', findRichText: true),
      findsOneWidget,
    );
    expect(find.byIcon(Icons.verified), findsOneWidget);

    await tester.tap(find.text('M1-3 Base 9-11k'));
    await tester.pumpAndSettle();
    expect(find.text('g1'), findsOneWidget);
    await tester.tapAt(const Offset(10, 10));
    await tester.pumpAndSettle();

    await tester.tap(find.text('Drill dm'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Passed 2026-12-16'), findsOneWidget);
    expect(find.text('how dm'), findsOneWidget);
    await tester.tapAt(const Offset(10, 10));
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const ValueKey('start-date')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();
    expect(coach.posts, isEmpty);

    await tester.tap(find.byKey(const ValueKey('start-date')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('20'));
    await tester.tap(find.text('OK'));
    await settle(tester);
    expect(lastPost(coach), [
      'settings',
      {'start_date': '2026-12-20'},
    ]);
  });

  testWidgets('a weekly drill and a lead-in say so; Today starts with it', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(1000, 3000);
    addTearDown(tester.view.reset);
    final json = stateJson();
    (json['plan'] as Map<String, dynamic>)['drills'] = [
      {...drillJson('flow'), 'warmup': true},
      {...drillJson('strafe'), 'lead_in': 'flow'},
      {
        ...drillJson('dm'),
        'weekly': {'weekday': 6, 'minutes': 90},
        'lead_in': 'flow',
      },
    ];
    await pumpScreen(tester, FakeCoach(state: json), PlanScreen.new);
    expect(find.textContaining('⟳ Sunday · 90′'), findsOneWidget);
    expect(
      find.textContaining('Lead-in: Drill strafe · Drill dm'),
      findsOneWidget,
    );
    await pumpScreen(tester, FakeCoach(state: json), TodayScreen.new);
    expect(find.text('Drill strafe'), findsOneWidget);
  });

  testWidgets('a plan without milestones', (tester) async {
    final json = stateJson()..['plan'] = {'start_date': '2026-12-15'};
    await pumpScreen(tester, FakeCoach(state: json), PlanScreen.new);
    await tester.tap(find.byKey(const ValueKey('start-date')));
    await tester.pumpAndSettle();
    expect(find.text('Start'), findsOneWidget);
  });

  testWidgets('progress: rating, match metrics, drills', (tester) async {
    _tall(tester);
    final json = stateJson(
      matches: [for (var i = 0; i < 12; i++) _match(i, i < 2 ? 60 : 90)],
    );
    await pumpScreen(tester, FakeCoach(state: json), ProgressScreen.new);
    expect(find.byType(LineChart), findsOneWidget);
    expect(find.text('Premier'), findsWidgets);

    await tester.tap(find.text('Matches'));
    await tester.pumpAndSettle();
    expect(find.textContaining('ADR: 90 (≥ 80) · before 60 ▲'), findsOne);
    expect(find.textContaining('Moving: 10 (≤ 15)'), findsOne);
    await tester.tap(find.textContaining('ADR: 90'));
    await tester.pumpAndSettle();
    expect(find.text('target ≥ 80'), findsOneWidget);
    expect(find.byType(LineChart), findsOneWidget);
    await tester.tapAt(const Offset(10, 10));
    await tester.pumpAndSettle();

    await tester.tap(find.text('Drills'));
    await tester.pumpAndSettle();
    expect(find.byType(LineChart), findsNWidgets(2));
    expect(find.text('Drill dm'), findsOneWidget);
    expect(find.text('gate ≥ 20'), findsWidgets);
    expect(find.text('gate ≤ 10'), findsWidgets);
  });

  testWidgets('progress with no matches and zero targets', (tester) async {
    _tall(tester);
    final none = stateJson(matches: [], sessions: []);
    await pumpScreen(tester, FakeCoach(state: none), ProgressScreen.new);
    await tester.tap(find.text('Matches'));
    await tester.pumpAndSettle();
    expect(find.text('Empty'), findsOneWidget);
    await tester.tap(find.text('Drills'));
    await tester.pumpAndSettle();
    expect(find.text('Empty'), findsOneWidget);
  });

  testWidgets('targets of 0 and values of 0 fill the bar', (tester) async {
    _tall(tester);
    final json = stateJson(
      matches: [
        {'_id': 'a', 'adr': 0, 'kd': 0},
      ],
    );
    json['targets'] = {
      'match': {
        'adr': {'target': 0, 'higher': true, 'label': 'ADR'},
        'kd': {'target': 1, 'higher': false, 'label': 'KD'},
      },
    };
    await pumpScreen(tester, FakeCoach(state: json), ProgressScreen.new);
    await tester.tap(find.text('Matches'));
    await tester.pumpAndSettle();
    final bars = tester.widgetList<LinearProgressIndicator>(
      find.byType(LinearProgressIndicator),
    );
    expect([for (final b in bars) b.value], [1.0, 1.0]);
    // Both on target: the dot says it, the bar keeps the theme's colour.
    final dots = tester.widgetList<AppDot>(find.byType(AppDot));
    expect(
      [for (final d in dots) d.tone],
      [AppPillTone.success, AppPillTone.success],
    );
  });
}

/// A view tall enough for the whole progress screen.
void _tall(WidgetTester tester) {
  tester.view.physicalSize = const Size(1000, 6000);
  addTearDown(tester.view.reset);
}
