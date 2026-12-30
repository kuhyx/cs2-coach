import 'package:cs2_coach/app.dart';
import 'package:cs2_coach/data/health.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:design_system/design_system.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_coach.dart';
import '../support/fake_player.dart';

void main() {
  test('reads /api/health leniently', () {
    final h = Health.fromJson({
      'cs2': {'present': true, 'ready': false, 'pct': 42.4},
      'units': {'cs2-coach-ingest.path': true},
      'demos': 7,
      'releases': {
        'active': true,
        'recent': [
          {'text': 'old'},
          {'text': 'diet_guard steps back'},
        ],
      },
    });
    expect(h.cs2Pct, 42.4);
    expect(h.units['cs2-coach-inputrec.service'], isFalse);
    expect(h.problems, 3);
    expect(h.lastRelease, 'diet_guard steps back');
    final empty = Health.fromJson(const {});
    expect(
      (empty.cs2Present, empty.demos, empty.lastRelease),
      (false, 0, null),
    );
  });

  Future<FakeCoach> open(WidgetTester tester, FakeCoach coach) async {
    tester.view
      ..physicalSize = const Size(1280, 800)
      ..devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final store = CoachStore(coach.api);
    addTearDown(store.dispose);
    await tester.pumpWidget(CoachApp(store: store, player: FakePlayer.new));
    await store.refresh();
    await tester.pump();
    return coach;
  }

  testWidgets('all well: a check, and the dialog lists it', (tester) async {
    await open(tester, FakeCoach());
    expect(find.byType(AppPlaces), findsOneWidget);
    expect(find.byTooltip('Health'), findsOneWidget);
    expect(find.byIcon(Icons.check_circle_outline), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('health')));
    await tester.pumpAndSettle();
    expect(find.text('ready'), findsOneWidget);
    expect(find.text('on'), findsNWidgets(3));
    expect(find.text('3'), findsOneWidget);
    expect(find.byIcon(Icons.lock_open), findsNothing);
    await tester.tap(find.text('Close'));
    await tester.pumpAndSettle();
    expect(find.text('Health'), findsNothing);
  });

  testWidgets('trouble: a warning with the count', (tester) async {
    final coach = FakeCoach()
      ..health = {
        'cs2': {'present': true, 'ready': false, 'pct': 61.6},
        'units': {'cs2-coach-inputrec.service': true},
        'demos': 0,
        'releases': {
          'active': true,
          'recent': [
            {'text': 'leetcode_guard steps back'},
          ],
        },
      };
    await open(tester, coach);
    expect(find.widgetWithText(Badge, '3'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('health')));
    await tester.pumpAndSettle();
    expect(find.text('62 % downloaded'), findsOneWidget);
    expect(find.text('off'), findsNWidgets(2));
    expect(find.text('Released'), findsOneWidget);
    expect(find.text('leetcode_guard steps back'), findsOneWidget);
  });

  testWidgets('no CS2, a past release; no health, no button', (tester) async {
    final coach = FakeCoach()
      ..health = {
        'cs2': {'present': false},
        'releases': {
          'active': false,
          'recent': [
            {'text': 'back after 103 s'},
          ],
        },
      };
    await open(tester, coach);
    await tester.tap(find.byKey(const ValueKey('health')));
    await tester.pumpAndSettle();
    expect(find.text('missing'), findsOneWidget);
    expect(find.text('Release'), findsOneWidget);
    await tester.tap(find.text('Close'));
    await tester.pumpAndSettle();
    coach.failing.add('/api/health');
    final store = CoachStore(coach.api);
    addTearDown(store.dispose);
    await store.refresh();
    expect(store.coachHealth, isNull);
  });
}
