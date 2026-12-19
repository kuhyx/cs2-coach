// kuhy, 2026-12-19: "are my thoughts and answers going anywhere? Is Claude
// reading them, for example to say if they are a good idea?"
import 'package:cs2_coach/screens/matches_screen.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_coach.dart';
import '../support/fixtures.dart';
import '../support/harness.dart';
import 'round_guide_test.dart' show guideJson;

Map<String, dynamic> _reviewed(Map<String, dynamic>? feedback) => {
  'match': 'm1',
  'tick': 12615,
  'round': 2,
  'date': '2026-12-19',
  'note': 'flash first',
  'feedback': ?feedback,
};

Future<FakeCoach> _open(WidgetTester tester, Map<String, dynamic> json) async {
  tester.view
    ..physicalSize = const Size(1000, 2400)
    ..devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  final coach = FakeCoach(state: json);
  await pumpScreen(
    tester,
    coach,
    (store) =>
        MatchScreen(store: store, match: store.state!.matches.first, tab: 2),
  );
  return coach;
}

void main() {
  testWidgets('his answers go with his note, next to the demo', (tester) async {
    final json = stateJson();
    final m = (json['matches'] as List).first as Map<String, dynamic>;
    ((m['flagged_rounds'] as List).first as Map<String, dynamic>)['guide'] =
        guideJson();
    final coach = await _open(tester, json);
    await tester.tap(find.text('lost opening duel'));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('q0-0')));
    await tester.tap(find.byKey(const ValueKey('q1-unsure')));
    await tester.tap(find.byKey(const ValueKey('q2-1')));
    await tester.pump();
    await tester.enterText(find.byKey(const ValueKey('review-note')), 'wait');
    await tester.pump();
    await tester.tap(find.byKey(const ValueKey('review-done')));
    await tester.pump();
    await tester.pump();
    expect(find.textContaining('Claude is reading it.'), findsOneWidget);
    await settle(tester);
    expect(coach.posts.last.$2['answers'], [
      {'q': 'Who shot first?', 'pick': 'You', 'demo': 'Him'},
      {'q': 'Could a teammate trade you?', 'pick': 'Not sure', 'demo': null},
      {'q': 'Were you still?', 'pick': 'No', 'demo': null},
      {'q': 'Did you check the corner?', 'pick': null, 'demo': null},
    ]);
  });

  testWidgets('Claude reading it, then its read lands with the poll', (
    tester,
  ) async {
    final json = stateJson();
    json['match_reviews'] = [
      _reviewed({'status': 'pending'}),
    ];
    final coach = await _open(tester, json);
    expect(find.text('Claude is reading your review…'), findsOneWidget);
    expect(find.text('Reviewed 2026-12-19: flash first'), findsOneWidget);
    await tester.tap(find.text('lost opening duel'));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('feedback-pending')), findsOneWidget);
    coach.state['match_reviews'] = [
      _reviewed({
        'status': 'done',
        'feedback': 'Good plan, wrong read.',
        'read': 'he shot first',
        'plan': 'a flash wins it',
        'corrections': ['you were moving'],
        'lessons': ['stop, then shoot'],
        'drill_changes': [
          {'title': 'Flash then peek'},
        ],
      }),
    ];
    // the next state poll
    await tester.pump(const Duration(seconds: 31));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('feedback-pending')), findsNothing);
    expect(find.text('Claude on your review'), findsOneWidget);
    for (final t in [
      'Good plan, wrong read.',
      'Your read: he shot first',
      'Your plan: a flash wins it',
      '• you were moving',
      'Next game: stop, then shoot',
      'For the drills: Flash then peek',
    ]) {
      expect(find.text(t), findsOneWidget, reason: t);
    }
    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(find.text('Claude: Good plan, wrong read.'), findsOneWidget);
  });

  testWidgets('a failed read; a bare done one; none at all', (tester) async {
    final json = stateJson();
    json['match_reviews'] = [
      _reviewed({'status': 'failed'}),
    ];
    final coach = await _open(tester, json);
    expect(find.text('Claude could not read this review.'), findsOneWidget);
    await tester.tap(find.text('lost opening duel'));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('feedback-failed')), findsOneWidget);
    coach.state['match_reviews'] = [
      _reviewed({'status': 'done'}),
    ];
    await tester.pump(const Duration(seconds: 31));
    await tester.pumpAndSettle();
    expect(find.text('Claude on your review'), findsOneWidget);
    expect(find.textContaining('Your read'), findsNothing);
    coach.state['match_reviews'] = [_reviewed(null)];
    await tester.pump(const Duration(seconds: 31));
    await tester.pumpAndSettle();
    expect(find.textContaining('Claude'), findsNothing);
    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('feedback-line')), findsNothing);
  });
}
