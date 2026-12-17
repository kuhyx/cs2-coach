// kuhy, 2026-12-17: "make each view mode of cs2-coach fit the phone screen
// without need of scrolling". Every tab and sub-tab on a 360x800 phone: no
// vertical scrolling (lists page sideways) and no overflow.
import 'package:cs2_coach/app.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'support/fake_coach.dart';
import 'support/fake_player.dart';
import 'support/fixtures.dart';

void _fits(WidgetTester tester, String where) {
  for (final e in find.byType(Scrollable).evaluate()) {
    final p = ((e as StatefulElement).state as ScrollableState).position;
    if (p.axis == Axis.vertical) {
      expect(p.maxScrollExtent, 0, reason: '$where scrolls');
    }
  }
}

Future<void> _tap(WidgetTester tester, Finder f) async {
  await tester.tap(f);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('every view fits a 360x800 phone', (tester) async {
    tester.view
      ..physicalSize = const Size(720, 1600)
      ..devicePixelRatio = 2
      ..padding = const FakeViewPadding(top: 48, bottom: 32);
    addTearDown(tester.view.reset);
    final json = stateJson(
      reviews: [for (var i = 0; i < 12; i++) reviewJson(id: '$i')],
      matches: [
        for (var i = 0; i < 15; i++)
          {
            '_id': 'm$i',
            '_date': '2026-12-${(i + 1).toString().padLeft(2, '0')}',
            'map': 'de_nuke',
            'adr': 70 + i,
            'moving_first_shots_pct': 20 - i,
            'summary': 'A long verdict ' * 20,
          },
      ],
    );
    final store = CoachStore(FakeCoach(state: json).api);
    addTearDown(store.dispose);
    await tester.pumpWidget(CoachApp(store: store, player: FakePlayer.new));
    await store.refresh();
    await tester.pumpAndSettle();
    for (final t in ['Today', 'Plan', 'Matches', 'Reviews', 'Progress']) {
      await _tap(tester, find.text(t).last);
      _fits(tester, t);
    }
    for (final t in ['Practice', 'Matches', 'Drills']) {
      await _tap(tester, find.widgetWithText(Tab, t));
      _fits(tester, 'Progress $t');
    }
    await _tap(tester, find.text('Matches').last);
    await _tap(tester, find.byType(ListTile).first);
    for (final t in ['Verdict', 'Numbers', 'Rounds']) {
      await _tap(tester, find.widgetWithText(Tab, t));
      _fits(tester, 'match $t');
    }
    await tester.pageBack();
    await tester.pumpAndSettle();
    await _tap(tester, find.text('Reviews').last);
    await _tap(tester, find.byType(ListTile).first);
    for (final t in ['Video', 'Analysis', 'Changes (1)']) {
      await _tap(tester, find.widgetWithText(Tab, t));
      _fits(tester, 'review $t');
    }
    await tester.pumpWidget(const SizedBox());
  });
}
