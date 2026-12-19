// Plan R2 (reports/review-plan-2026-12-19.md): a kind he already reads
// right asks "Same as round X?" first; Yes saves it, No opens the guide.
import 'package:cs2_coach/data/round_guide.dart';
import 'package:cs2_coach/screens/matches_screen.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_coach.dart';
import '../support/fixtures.dart';
import '../support/harness.dart';
import 'round_guide_test.dart' show guideJson;

const _confirm = <String, Object>{
  'q': 'Same as round 14?',
  'options': ['Yes', 'No'],
  'of': 'r1',
  'earlier': 'stop first',
  'read': 'Correct. You moved.',
  'note': 'Same as round 14: stop first',
};

Future<FakeCoach> _open(WidgetTester tester, {bool reviewed = false}) async {
  tester.view
    ..physicalSize = const Size(1000, 2400)
    ..devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  final json = stateJson();
  final m = (json['matches'] as List).first as Map<String, dynamic>;
  ((m['flagged_rounds'] as List).first as Map<String, dynamic>)['guide'] = {
    ...guideJson(),
    'confirm': _confirm,
  };
  if (reviewed) {
    json['match_reviews'] = [
      {
        'match': 'm1',
        'tick': 12615,
        'round': 2,
        'date': '2026-12-19',
        'note': 'stop',
      },
    ];
  }
  final coach = FakeCoach(state: json);
  await pumpScreen(
    tester,
    coach,
    (store) =>
        MatchScreen(store: store, match: store.state!.matches.first, tab: 2),
  );
  await tester.tap(find.text('lost opening duel'));
  await tester.pumpAndSettle();
  return coach;
}

void main() {
  test('a confirm reads leniently', () {
    expect(GuideConfirm.fromJson(null), isNull);
    expect(GuideConfirm.fromJson(<String, dynamic>{'q': 'Same?'}), isNull);
    expect(GuideConfirm.fromJson(<String, dynamic>{'note': 'x'}), isNull);
    final c = GuideConfirm.fromJson(<String, dynamic>{
      'q': 'Same?',
      'note': 'n',
    })!;
    expect((c.q, c.note, c.earlier, c.read), ('Same?', 'n', '', ''));
    expect(RoundGuide.fromJson(guideJson())!.confirm, isNull);
    expect(c.answer(same: false), {'q': 'Same?', 'pick': 'No', 'demo': null});
  });

  testWidgets('Yes saves it as the earlier round, no guide, no note', (
    tester,
  ) async {
    final coach = await _open(tester);
    expect(find.text('Same as round 14?'), findsOneWidget);
    expect(find.text('You wrote then: stop first'), findsOneWidget);
    expect(find.text('Claude: Correct. You moved.'), findsOneWidget);
    expect(find.byKey(const ValueKey('q0-0')), findsNothing);
    expect(find.byKey(const ValueKey('review-note')), findsNothing);
    await tester.tap(find.byKey(const ValueKey('confirm-yes')));
    await tester.pump();
    await tester.pump();
    expect(find.textContaining('Claude is reading it.'), findsOneWidget);
    await settle(tester);
    final (action, body) = coach.posts.last;
    expect(action, 'review');
    expect(body['note'], 'Same as round 14: stop first');
    expect(body['answers'], [
      {'q': 'Same as round 14?', 'pick': 'Yes', 'demo': null},
    ]);
    expect(find.text('Review round 2'), findsNothing);
  });

  testWidgets('No opens the whole guide and says so with the answers', (
    tester,
  ) async {
    final coach = await _open(tester);
    await tester.tap(find.byKey(const ValueKey('confirm-no')));
    await tester.pumpAndSettle();
    expect(find.text('Same as round 14?'), findsNothing);
    await tester.tap(find.byKey(const ValueKey('q0-1')));
    await tester.enterText(find.byKey(const ValueKey('review-note')), 'aim');
    await tester.pump();
    await tester.tap(find.byKey(const ValueKey('review-done')));
    await settle(tester);
    final answers = coach.posts.last.$2['answers'] as List;
    expect(answers.first, {
      'q': 'Same as round 14?',
      'pick': 'No',
      'demo': null,
    });
    expect(answers[1], {'q': 'Who shot first?', 'pick': 'Him', 'demo': 'Him'});
    expect(coach.posts.last.$2['note'], 'aim');
  });

  testWidgets('a round he reviewed reopens on the whole guide', (tester) async {
    final coach = await _open(tester, reviewed: true);
    expect(find.text('Same as round 14?'), findsNothing);
    expect(find.byKey(const ValueKey('q0-0')), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('review-done')));
    await settle(tester);
    final answers = coach.posts.last.$2['answers'] as List;
    expect((answers.first as Map)['q'], 'Who shot first?');
  });
}
