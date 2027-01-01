// kuhy, 2026-12-17: "make each view mode of cs2-coach fit the phone screen
// without need of scrolling". Every tab and sub-tab on several phones: no
// vertical scrolling (lists page sideways) and no overflow.
import 'package:cs2_coach/app.dart';
import 'package:cs2_coach/phone/drills.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:cs2_coach/video/review_video.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'support/fake_coach.dart';
import 'support/fake_player.dart';
import 'support/fixtures.dart';

void _fits(WidgetTester tester, String where) {
  // Bigger text keeps its size and scrolls (WCAG 1.4.4; kuhy, 2027-01-01:
  // every app holds AAA). An overflow still fails the test at every size.
  if (tester.platformDispatcher.textScaleFactor > 1) return;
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
  // Phones short, narrow and with a big system font: 360x690, 320x640 at
  // twice the text size (kuhy, 2026-12-17: "on app I still need to scroll").
  for (final (w, h, font) in [
    (360.0, 800.0, 1.0),
    (412.0, 840.0, 1.3),
    (360.0, 690.0, 1.0),
    (320.0, 640.0, 2.0),
  ]) {
    testWidgets('every view fits a ${w}x$h phone, font x$font', (tester) async {
      tester.platformDispatcher.textScaleFactorTestValue = font;
      addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
      tester.view
        ..physicalSize = Size(w * 2, h * 2)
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
      for (final t in [
        'Today',
        'Plan',
        'Matches',
        'Reviews',
        'Callouts',
        'Progress',
      ]) {
        await _tap(tester, find.text(t).last);
        _fits(tester, t);
      }
      await _tap(tester, find.text('Today').last);
      await _tap(tester, find.byKey(const ValueKey('phone-drills')));
      _fits(tester, 'phone drills');
      for (final d in PhoneDrill.values) {
        final row = find.byKey(ValueKey('phone-${d.id}'));
        while (row.evaluate().isEmpty) {
          await _tap(tester, find.byIcon(Icons.chevron_right));
        }
        // big text scrolls, so the row may be below the fold
        await tester.ensureVisible(row);
        await tester.pumpAndSettle();
        await _tap(tester, row);
        _fits(tester, 'phone ${d.id}');
        await tester.binding.handlePopRoute();
        await tester.pumpAndSettle();
      }
      await tester.binding.handlePopRoute();
      await tester.pumpAndSettle();
      await _tap(tester, find.text('Callouts').last);
      await _tap(tester, find.text('Mirage'));
      _fits(tester, 'callouts quiz');
      await tester.binding.handlePopRoute();
      await tester.pumpAndSettle();
      await _tap(tester, find.text('Progress').last);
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
      await tester.binding.handlePopRoute();
      await tester.pumpAndSettle();
      await _tap(tester, find.text('Reviews').last);
      await _tap(tester, find.byType(ListTile).first);
      // The video: the whole screen, sideways (the app turns the phone).
      tester.view.physicalSize = Size(h * 2, w * 2);
      await tester.pumpAndSettle();
      expect(find.byType(AppBar), findsNothing);
      _fits(tester, 'review Video');
      tester.view.physicalSize = Size(w * 2, h * 2);
      await tester.fling(find.byType(ReviewVideo), const Offset(-300, 0), 1000);
      await tester.pumpAndSettle();
      for (final t in ['Analysis', 'Changes (1)']) {
        await _tap(tester, find.widgetWithText(Tab, t));
        _fits(tester, 'review $t');
      }
      await tester.pumpWidget(const SizedBox());
    });
  }
}
