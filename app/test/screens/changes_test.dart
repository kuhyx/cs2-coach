import 'package:cs2_coach/data/changes.dart';
import 'package:cs2_coach/screens/today_screen.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_coach.dart';
import '../support/fixtures.dart';
import '../support/harness.dart';

Map<String, dynamic> _item(
  String sha, [
  Map<String, dynamic> more = const {},
]) => {'sha': sha, 'title': 'title $sha', 'date': '2026-12-20 14:00', ...more};

FakeCoach _coach(List<Map<String, dynamic>> items) => FakeCoach(
  state: {
    ...stateJson(),
    'changes': {
      'nades': {'since': '2026-12-20 13:21', 'items': items},
    },
  },
);

Future<void> _open(WidgetTester tester) async {
  await tester.tap(find.byKey(const ValueKey('changes-nades')));
  await tester.pumpAndSettle();
}

void main() {
  test('an older coach sends no changes', () {
    expect(parseChanges(null), isEmpty);
    final c = parseChanges({
      'nades': {
        'since': 's',
        'items': [
          {'sha': 'a'},
        ],
      },
    })['nades']!;
    expect(c.since, 's');
    expect(c.items.single.sha, 'a');
    expect(c.items.single.down, isFalse);
    expect(c.open, 1);
  });

  testWidgets('no changes: no button on the row', (tester) async {
    await pumpScreen(tester, FakeCoach(), TodayScreen.new);
    expect(find.byKey(const ValueKey('changes-nades')), findsNothing);
  });

  testWidgets('he reads a change and keeps it, neutral or up', (tester) async {
    final coach = _coach([_item('a'), _item('b')])
      ..bodies['a'] = 'the whole message';
    await pumpScreen(tester, coach, TodayScreen.new, themed: true);
    expect(find.text('2 new'), findsOneWidget);
    await _open(tester);
    expect(
      find.text('Drill nades: changes since 2026-12-20 13:21'),
      findsOneWidget,
    );
    await tester.tap(find.text('title a'));
    await tester.pumpAndSettle();
    expect(find.text('the whole message'), findsOneWidget);
    await tester.tap(find.text('Close'));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('rate-neutral-a')));
    await settle(tester);
    expect(lastPost(coach), [
      'change_rating',
      {'sha': 'a', 'rating': 'neutral', 'note': ''},
    ]);
    await tester.tap(find.byKey(const ValueKey('rate-up-b')));
    await settle(tester);
    expect(lastPost(coach), [
      'change_rating',
      {'sha': 'b', 'rating': 'up', 'note': ''},
    ]);
  });

  testWidgets('a body that does not load says so', (tester) async {
    final coach = _coach([_item('a')])..failing.add('/api/change/a');
    await pumpScreen(tester, coach, TodayScreen.new, themed: true);
    await _open(tester);
    await tester.tap(find.text('title a'));
    await tester.pumpAndSettle();
    expect(find.text('Could not load it'), findsOneWidget);
  });

  testWidgets('a thumbs down needs his words, then reverts', (tester) async {
    final coach = _coach([_item('a')]);
    await pumpScreen(tester, coach, TodayScreen.new, themed: true);
    await _open(tester);
    await tester.tap(find.byKey(const ValueKey('rate-down-a')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Cancel'));
    await settle(tester);
    expect(coach.posts, isEmpty);
    await tester.tap(find.byKey(const ValueKey('rate-down-a')));
    await tester.pumpAndSettle();
    final revert = find.byKey(const ValueKey('revert'));
    expect(tester.widget<FilledButton>(revert).onPressed, isNull);
    await tester.enterText(find.byKey(const ValueKey('why')), ' too fast ');
    await tester.pump();
    await tester.tap(revert);
    await settle(tester);
    expect(lastPost(coach), [
      'change_rating',
      {'sha': 'a', 'rating': 'down', 'note': 'too fast'},
    ]);
  });

  testWidgets("a down shows its revert's state", (tester) async {
    final coach = _coach([
      _item('a', {'rating': 'down', 'state': 'reverting'}),
      _item('b', {'rating': 'down', 'state': 'live'}),
      _item('c', {'rating': 'down', 'state': 'failed', 'why': 'conflict'}),
    ]);
    await pumpScreen(tester, coach, TodayScreen.new, themed: true);
    expect(find.text('changes'), findsOneWidget);
    await _open(tester);
    expect(find.text('reverting…'), findsOneWidget);
    expect(find.text('reverted, live'), findsOneWidget);
    expect(find.text('failed: conflict'), findsOneWidget);
    expect(find.byKey(const ValueKey('rate-up-a')), findsNothing);
  });

  testWidgets('every down live: the button goes', (tester) async {
    final coach = _coach([
      _item('b', {'rating': 'down', 'state': 'live'}),
    ]);
    await pumpScreen(tester, coach, TodayScreen.new, themed: true);
    expect(find.byKey(const ValueKey('changes-nades')), findsNothing);
  });
}
