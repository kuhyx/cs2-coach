import 'package:cs2_coach/data/rung_ask.dart';
import 'package:cs2_coach/screens/today_screen.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_coach.dart';
import '../support/fixtures.dart';
import '../support/harness.dart';

Map<String, dynamic> askJson({int initial = 4}) => {
  'drill': 'spray',
  'date': '2026-12-22',
  'why': 'dropped',
  'minutes': 33,
  'question': 'Highest rung cleared?',
  'gun': 'AK-47',
  'choices': [
    {'value': 2, 'label': 'none'},
    {'value': 3, 'label': 'AK-47 10% mode 3, dot 2'},
    {'value': 4, 'label': 'AK-47 10% mode 3, dot 1'},
  ],
  'initial': initial,
};

void main() {
  // review 1797797687: verified, 33 of 32 min, ended "dropped": the rung lost
  testWidgets('a dropped spray session asks its rung on Today', (tester) async {
    final coach = FakeCoach(state: stateJson()..['rung_ask'] = askJson());
    await pumpScreen(tester, coach, TodayScreen.new);
    expect(find.text('Highest rung cleared?'), findsOneWidget);
    expect(find.textContaining('ended dropped with no rung'), findsOneWidget);
    expect(find.text('AK-47 10% mode 3, dot 1'), findsOneWidget); // measured
    await tester.tap(find.byKey(const ValueKey('rung-ask')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('AK-47 10% mode 3, dot 2').last);
    await tester.pumpAndSettle();
    coach.state.remove('rung_ask');
    await tester.tap(find.byKey(const ValueKey('rung-save')));
    await tester.pumpAndSettle();
    expect(find.text('Rung saved'), findsOneWidget);
    await settle(tester);
    expect(lastPost(coach), [
      'spray_rung',
      {'value': 3},
    ]);
    expect(find.text('Highest rung cleared?'), findsNothing);
  });

  testWidgets('a new question picks its own measured rung', (tester) async {
    final coach = FakeCoach(state: stateJson()..['rung_ask'] = askJson());
    final store = await pumpScreen(tester, coach, TodayScreen.new);
    coach.state['rung_ask'] = askJson(initial: 2);
    await store.refresh();
    await tester.pumpAndSettle();
    expect(find.text('none'), findsOneWidget);
  });

  testWidgets("the drill's start waits for the answer", (tester) async {
    final coach = FakeCoach(state: stateJson()..['rung_ask'] = askJson())
      ..postReplies['start'] = (409, {'error': 'rung'});
    await pumpScreen(tester, coach, TodayScreen.new);
    await tester.tap(find.byKey(const ValueKey('start-nades')));
    await tester.pumpAndSettle();
    expect(find.text('Save the rung asked above first'), findsOneWidget);
    await settle(tester);
  });

  test('a question parses, or is none', () {
    expect(RungAsk.parse(null), isNull);
    expect(RungAsk.parse({'choices': <Object>[]}), isNull);
    final q = RungAsk.parse(askJson(initial: 9))!; // off the list: "none"
    expect((q.initial, q.gun, q.minutes, q.drill), (2, 'AK-47', 33.0, 'spray'));
  });
}
