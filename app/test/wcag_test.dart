/// Every screen, sheet, dialog, empty and error state at WCAG 2.2 AAA.
library;

import 'package:cs2_coach/app.dart';
import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:design_system/testing.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'support/fake_coach.dart';
import 'support/fake_player.dart';
import 'support/fixtures.dart';

typedef _Steps = Future<void> Function(WidgetTester tester);

Future<void> _tap(WidgetTester tester, Finder what) async {
  await tester.ensureVisible(what.first);
  await tester.tap(what.first);
  await tester.pumpAndSettle();
}

Finder _key(String key) => find.byKey(ValueKey(key));

/// The app over [coach] on a phone, then [steps], then the measure.
void _check(String name, FakeCoach Function() coach, [_Steps? steps]) =>
    testWidgets('$name holds WCAG AAA', (tester) async {
      tester.view
        ..physicalSize = const Size(400, 800)
        ..devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      final fake = coach();
      final store = CoachStore(fake.api);
      addTearDown(store.dispose);
      await tester.pumpWidget(CoachApp(store: store, player: FakePlayer.new));
      await store.refresh();
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 300));
      await steps?.call(tester);
      await expectWcagAaa(tester);
    });

FakeCoach _usual() => FakeCoach(state: stateJson(reviews: [reviewJson()]));

_Steps _tab(String tab) =>
    (tester) => _tap(tester, find.text(tab).last);

void main() {
  for (final tab in [
    'Today',
    'Plan',
    'Progress',
    'Matches',
    'Reviews',
    'Callouts',
  ]) {
    _check(tab, _usual, _tab(tab));
  }

  for (final tab in ['Matches', 'Reviews', 'Progress']) {
    _check(
      'empty $tab',
      () => FakeCoach(
        state: stateJson(matches: [], sessions: []),
      ),
      _tab(tab),
    );
  }

  _check('a coach that does not answer', () => FakeCoach()..down = true);

  _check(
    'a refused token',
    () => FakeCoach()
      ..token = 'secret'
      ..api.config = const CoachConfig(baseUrl: 'http://pc:8765', token: ''),
  );

  _check(
    'the connect dialog',
    () => FakeCoach()
      ..token = 'secret'
      ..api.config = const CoachConfig(baseUrl: 'http://pc:8765', token: ''),
    (tester) => _tap(tester, _key('connect-start')),
  );

  _check('the health dialog', _usual, (tester) => _tap(tester, _key('health')));

  _check(
    'the Steam dialog',
    () => _usual()..steamToken = 'missing',
    (tester) => _tap(tester, _key('steam-connect')),
  );

  _check('a running drill', () {
    return FakeCoach(
      state: stateJson(
        active: {
          'drill': 'dm',
          'target': '20 kills',
          'stage': 'score',
          'block': '1',
          'evidence': {'active_min': 2.5, 'need_min': 10},
        },
      ),
    );
  });

  _check(
    "a drill's sheet",
    _usual,
    (tester) => _tap(
      tester,
      find.descendant(
        of: find.byType(ListTile),
        matching: find.byIcon(Icons.radio_button_unchecked),
      ),
    ),
  );

  _check(
    'the sheet of the games hours',
    _usual,
    (tester) => _tap(tester, _key('week-Games')),
  );

  _check(
    'the drill hours dialog',
    _usual,
    (tester) => _tap(tester, _key('week-Drills')),
  );

  _check("a phase's sheet", _usual, (tester) async {
    await _tab('Plan')(tester);
    await _tap(tester, find.textContaining('Base'));
  });

  _check('a match', _usual, (tester) async {
    await _tab('Matches')(tester);
    await _tap(tester, find.textContaining('Mirage'));
  });

  _check('a review', _usual, (tester) async {
    await _tab('Reviews')(tester);
    await _tap(tester, find.byType(ListTile));
  });

  _check('a map of callouts', _usual, (tester) async {
    await _tab('Callouts')(tester);
    await _tap(tester, find.text('Mirage'));
  });

  _check(
    'the phone drills',
    _usual,
    (tester) => _tap(tester, find.byIcon(Icons.phone_android)),
  );
  _check(
    'a phone drill',
    _usual,
    (tester) => _tap(tester, _key('phone-start-nades')),
  );

  _check('a round on the map', _usual, (tester) async {
    await _tab('Matches')(tester);
    await _tap(tester, find.textContaining('Mirage'));
    await _tap(tester, find.text('Rounds'));
    await _tap(tester, _key('map-0'));
  });
}
