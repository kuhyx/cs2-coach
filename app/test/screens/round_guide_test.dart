import 'package:cs2_coach/data/round_guide.dart';
import 'package:cs2_coach/screens/matches_screen.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_coach.dart';
import '../support/fixtures.dart';
import '../support/harness.dart';

Map<String, dynamic> guideJson() => {
  'jumps': [
    {'label': 'The set-up', 'cmd': 'demo_gototick 12615'},
    {'label': 'Your crosshair', 'cmd': 'demo_gototick 12900; demo_pause'},
  ],
  'facts': {
    'my_gun': 'AK-47',
    'his_gun': 'MP5-SD',
    'my_hp': 76,
    'nades': ['flashbang'],
  },
  'questions': [
    {
      'q': 'Who shot first?',
      'options': ['You', 'Him', 'The same moment'],
      'answer': 1,
      'why': '0.25 s apart',
    },
    {
      'q': 'Could a teammate trade you?',
      'options': ['Yes', 'No'],
      'answer': null,
    },
  ],
};

void main() {
  test('a guide reads leniently', () {
    expect(RoundGuide.fromJson(null), isNull);
    final g = RoundGuide.fromJson(<String, dynamic>{
      'questions': [
        {
          'q': 'x',
          'options': ['a'],
          'answer': 3,
        },
      ],
    })!;
    expect(g.jumps, isEmpty);
    expect(g.nades, isEmpty);
    expect((g.myGun, g.myHp), ('', null));
    expect(g.questions.single.answer, isNull);
  });

  testWidgets('a guided review: stops to copy, questions answered first', (
    tester,
  ) async {
    tester.view
      ..physicalSize = const Size(1200, 2400)
      ..devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final json = stateJson();
    final m = (json['matches'] as List).first as Map<String, dynamic>;
    ((m['flagged_rounds'] as List).first as Map<String, dynamic>)['guide'] =
        guideJson();
    String? copied;
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
      SystemChannels.platform,
      (call) async {
        if (call.method == 'Clipboard.setData') {
          copied = (call.arguments as Map)['text'] as String?;
        }
        return null;
      },
    );
    addTearDown(
      () => tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
        SystemChannels.platform,
        null,
      ),
    );
    await pumpScreen(
      tester,
      FakeCoach(state: json),
      (store) =>
          MatchScreen(store: store, match: store.state!.matches.first, tab: 2),
    );
    await tester.tap(find.text('lost opening duel'));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('copy-cmd')), findsNothing);
    expect(
      find.text('your AK-47, 76 HP · his MP5-SD · you threw: flashbang'),
      findsOneWidget,
    );
    expect(find.text('2. Your crosshair'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('jump-1')));
    await tester.pump();
    expect(copied, 'demo_gototick 12900; demo_pause');
    await tester.pumpAndSettle();

    expect(find.textContaining('0.25 s apart'), findsNothing);
    await tester.tap(find.byKey(const ValueKey('q0-0')));
    await tester.pump();
    expect(find.text('The demo says Him: 0.25 s apart'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('q0-1')));
    await tester.pump();
    expect(find.text('Right: 0.25 s apart'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('q1-1')));
    await tester.pump();
    expect(find.textContaining('No right answer here'), findsOneWidget);
  });

  testWidgets('a guide without guns says nothing of them', (tester) async {
    final json = stateJson();
    final m = (json['matches'] as List).first as Map<String, dynamic>;
    ((m['flagged_rounds'] as List).first as Map<String, dynamic>)['guide'] =
        guideJson()..['facts'] = {'my_gun': 'AK-47'};
    await pumpScreen(
      tester,
      FakeCoach(state: json),
      (store) =>
          MatchScreen(store: store, match: store.state!.matches.first, tab: 2),
    );
    await tester.tap(find.text('lost opening duel'));
    await tester.pumpAndSettle();
    expect(find.text('your AK-47'), findsOneWidget);
  });
}
