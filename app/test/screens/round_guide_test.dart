import 'package:cs2_coach/data/round_guide.dart';
import 'package:cs2_coach/map/replay_view.dart';
import 'package:cs2_coach/screens/matches_screen.dart';
import 'package:cs2_coach/screens/round_guide_view.dart';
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
    {
      'label': 'Your first shot, at quarter speed: were you still?',
      'cmd': 'demo_gototick 12920; demo_timescale 0.25',
      't': -0.5,
    },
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
      'hint': 'his shot first in the feed',
      'jump': 1,
    },
    {
      'q': 'Could a teammate trade you?',
      'options': ['Yes', 'No'],
      'answer': null,
      't': 1.5,
    },
    {
      'q': 'Were you still?',
      'options': ['Yes', 'No'],
    },
    {
      'q': 'Did you check the corner?',
      'options': ['Yes', 'No'],
      'jump': 9,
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
    expect((g.questions.single.hint, g.stopOf(g.questions.single)), ('', null));
    final j = RoundGuide.fromJson(guideJson())!;
    expect(
      [for (final s in j.jumps) (s.t, s.quarter)],
      [(-5.0, false), (-3.0, false), (-0.5, true)],
    );
    expect(j.jumps.first.name, 'The set-up');
    expect(j.stopOf(j.questions[1])!.t, 1.5);
    expect(fromMoment(-5), '5 s before');
    expect(fromMoment(1.5), '1.5 s after');
    expect(
      const GuideJump(t: 0, label: 'x at quarter speed: y').quarter,
      isTrue,
    );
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
    final view = tester.widget<ReplayView>(find.byType(ReplayView));
    expect((view.moment, view.start), (1.5, -5));
    expect(find.text('0:00 / 0:03'), findsOneWidget);
    // his first shot plays at quarter speed from 0.5 s before his death
    await tester.tap(find.byKey(const ValueKey('jump-2')));
    await tester.pump();
    expect(find.text('0.25×'), findsOneWidget);
    expect(find.byTooltip('Pause'), findsOneWidget);
    await tester.pump(const Duration(seconds: 1));
    await tester.pump(const Duration(seconds: 1));
    await tester.tap(find.byKey(const ValueKey('jump-1')));
    await tester.pump();
    expect(find.byTooltip('Play'), findsOneWidget);
    expect(find.text('1×'), findsOneWidget);
    // nothing done for a minute and nothing playing: the count stops
    await tester.pump(const Duration(seconds: 59));
    await tester.pump(const Duration(seconds: 1));
    expect(find.textContaining('Counted: 1 min'), findsOneWidget);
    await tester.pump(const Duration(minutes: 3));
    expect(find.textContaining('Counted: 1 min'), findsOneWidget);
    await tester.sendKeyEvent(LogicalKeyboardKey.keyA);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
    await tester.pump(const Duration(minutes: 1));
    expect(find.textContaining('Counted: 1 min'), findsOneWidget);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
    await tester.tap(find.text('Watch it in CS2 instead'));
    await tester.pumpAndSettle();
    expect(
      find.text('your AK-47, 76 HP · his MP5-SD · you threw: flashbang'),
      findsOneWidget,
    );
    expect(find.text('2. Your crosshair'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('copy-1')));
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
    // not sure: the demo's answer, the hint, a seek to where it shows
    await tester.tap(find.byKey(const ValueKey('q0-unsure')));
    await tester.pump();
    expect(find.textContaining('Look at'), findsNothing);
    for (final i in [2, 3]) {
      await tester.tap(find.byKey(ValueKey('q$i-unsure')));
      await tester.pump();
    }
    expect(
      find.text('Watch the replay at "The set-up", then pick.'),
      findsNWidgets(2),
    );
    await tester.tap(find.byKey(const ValueKey('q2-0')));
    await tester.pump();
    expect(find.text('Watch the replay at "The set-up", then pick.'), findsOne);
  });

  testWidgets('a guide without guns says nothing of them', (tester) async {
    tester.view
      ..physicalSize = const Size(800, 2400)
      ..devicePixelRatio = 1;
    addTearDown(tester.view.reset);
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

  testWidgets('a wide window: the replay left, the questions right', (
    tester,
  ) async {
    tester.view
      ..physicalSize = const Size(1400, 900)
      ..devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final json = stateJson();
    final m = (json['matches'] as List).first as Map<String, dynamic>;
    final flag = (m['flagged_rounds'] as List).first as Map<String, dynamic>;
    flag['guide'] = {
      'jumps': <Object>[],
      'questions': [
        {
          'q': 'Who shot first?',
          'options': ['You', 'Him'],
          'answer': 1,
          'why': '0.25 s apart',
          'hint': 'the feed',
          't': -1,
        },
        {
          'q': 'Why?',
          'options': ['a'],
        },
      ],
    };
    flag['death_tick'] = 250;
    final coach = FakeCoach(state: json);
    ((coach.replay['rounds'] as List).first as Map<String, dynamic>)['tick0'] =
        0;
    await pumpScreen(
      tester,
      coach,
      (store) =>
          MatchScreen(store: store, match: store.state!.matches.first, tab: 2),
    );
    await tester.tap(find.text('lost opening duel'));
    await tester.pumpAndSettle();
    final view = tester.widget<ReplayView>(find.byType(ReplayView));
    expect((view.initialRound, view.moment), (0, 250 / 64));
    expect(
      tester.getCenter(find.byType(ReplayView)).dx,
      lessThan(tester.getCenter(find.text('Who shot first?')).dx),
    );
    await tester.tap(find.byKey(const ValueKey('q0-unsure')));
    await tester.tap(find.byKey(const ValueKey('q1-unsure')));
    await tester.pump();
    expect(
      find.text('The demo says Him: 0.25 s apart. Look at: the feed.'),
      findsOneWidget,
    );
    expect(find.text('Watch the replay at the moment, then pick.'), findsOne);
    await tester.tap(find.text('Watch it in CS2 instead'));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('copy-cmd')), findsOneWidget);
  });
}
