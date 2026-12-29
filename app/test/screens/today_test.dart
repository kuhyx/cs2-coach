import 'package:cs2_coach/screens/today_screen.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_coach.dart';
import '../support/fixtures.dart';
import '../support/harness.dart';

void main() {
  testWidgets("today's one drill starts on the PC", (tester) async {
    final coach = FakeCoach();
    await pumpScreen(tester, coach, TodayScreen.new);
    expect(find.text('Drill nades'), findsOneWidget);
    expect(find.text('Drill strafe'), findsNothing);
    expect(find.text('Drill dm'), findsNothing);
    expect(find.text('how nades'), findsOneWidget);
    expect(find.text("Today's drill"), findsOneWidget);
    expect(find.text('0/1 · 10′'), findsOneWidget);
    expect(find.text('Drill week'), findsOneWidget);
    expect(find.textContaining('Month 1: Base'), findsOneWidget);
    expect(find.textContaining('9100 · plan today'), findsOneWidget);
    await tester.tap(find.text('Drill nades'));
    await tester.pumpAndSettle();
    expect(find.text('Gate: gate nades'), findsOneWidget);
    expect(find.text('where nades'), findsOneWidget);
    await tester.tapAt(const Offset(10, 10));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('start-nades')));
    await settle(tester);
    expect(lastPost(coach), [
      'start',
      {'drill': 'nades'},
    ]);
  });

  testWidgets('every gate passed: the day keeps it sharp', (tester) async {
    final json =
        stateJson(
            sessions: [
              {'drill': 'a', 'date': '2026-12-15', 'value': 1, '_i': 0},
            ],
          )
          ..['plan'] = {
            'start_date': '2026-12-15',
            'drills': [drillJson('a', target: 0, higher: true)],
            'pass_streak': 1,
            'day_minutes': [50, 25, 25, 25, 50, 90, 90],
          };
    await pumpScreen(tester, FakeCoach(state: json), TodayScreen.new);
    expect(find.text('how a'), findsOneWidget);
    expect(find.text('0/1 · 25′'), findsOneWidget);
  });

  testWidgets('the week counts the minutes played', (tester) async {
    // every drill's minutes played for the week's days, as today's plan and
    // the lock count them (kuhy, 2026-12-18: "THE SAME EXACT LOGIC EVERYWHERE")
    final json = stateJson()
      ..['played'] = {
        '2026-12-15': {'dm': 80},
        '2026-12-16': {'strafe': 6, 'nades': 4},
        '2026-12-13': {'dm': 600}, // the week runs Mon 14..Sun 20
        '2026-12-21': {'dm': 600},
      };
    await pumpScreen(tester, FakeCoach(state: json), TodayScreen.new);
    expect(find.textContaining('Drills 1.5/6 h'), findsOneWidget);
  });

  testWidgets("the week counts its games' minutes, Premier or not", (
    tester,
  ) async {
    // kuhy, 2026-12-18: "regular ranked ones, the ones on mirage and de dust 2"
    final json = stateJson()
      ..['matches'] = [
        {'_id': 'a', '_date': '2026-12-13', 'map': 'de_dust2', 'minutes': 35},
        {'_id': 'b', '_date': '2026-12-15', 'map': 'de_dust2', 'minutes': 33},
        {'_id': 'c', '_date': '2026-12-15', 'map': 'de_mirage', 'minutes': 27},
        {'_id': 'd', '_date': '2026-12-20', 'map': 'de_inferno'},
        {'_id': 'e', '_date': '2026-12-21', 'map': 'de_nuke', 'minutes': 40},
      ];
    await pumpScreen(tester, FakeCoach(state: json), TodayScreen.new);
    expect(find.textContaining('Games 1/3 h'), findsOneWidget);
  });

  testWidgets('a crashed drill resumes with the minutes it had left', (
    tester,
  ) async {
    // the day's minutes left: its 3 played, the crashed session's, come off
    final coach = FakeCoach(
      state: stateJson()
        ..['resume'] = ['nades', 7]
        ..['played'] = {
          '2026-12-16': {'nades': 3},
        },
    );
    await pumpScreen(tester, coach, TodayScreen.new);
    expect(find.text('3/10′'), findsOneWidget);
    expect(find.byTooltip('Resume in CS2 on the PC: 7′ left'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('start-nades')));
    await tester.pump();
    expect(find.textContaining('Resuming Drill nades'), findsOneWidget);
    await settle(tester);
    expect(lastPost(coach), [
      'start',
      {'drill': 'nades'},
    ]);
  });

  testWidgets('a drill played in full is not on the list', (tester) async {
    final json = stateJson()
      ..['played'] = {
        '2026-12-16': {'nades': 12},
      };
    await pumpScreen(tester, FakeCoach(state: json), TodayScreen.new);
    // kuhy, 2026-12-19: "why do I still see those cs2 peek drill in cs2
    // coach if I supposedly finished them already"
    expect(find.text('Drill nades'), findsNothing);
    expect(find.byKey(const ValueKey('start-nades')), findsNothing);
    expect(find.textContaining('Done for today'), findsOneWidget);
    expect(find.text('1/1'), findsOneWidget);
  });

  testWidgets('a tall screen wraps the drill text, a short one cuts it', (
    tester,
  ) async {
    int lines() => tester.widget<Text>(find.text('how nades')).maxLines!;
    tester.view.physicalSize = const Size(2000, 3000);
    addTearDown(tester.view.reset);
    await pumpScreen(tester, FakeCoach(), TodayScreen.new);
    expect(lines(), 9);
    expect(tester.widget<Text>(find.text('Drill nades')).maxLines, 3);
    tester.view.physicalSize = const Size(2000, 900);
    await tester.pumpAndSettle();
    expect(lines(), lessThan(9));
  });

  test('rows share the height in lines, 1 to 12', () {
    expect(rowLines(60, 1), 1);
    expect(rowLines(100, 1), 3);
    expect(rowLines(1000, 1), 12);
    expect(rowLines(100, 0), 1);
    expect(rowLines(double.infinity, 1), 1);
  });

  testWidgets('a day the lock still wants minutes for is not done', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(1000, 3000);
    addTearDown(tester.view.reset);
    final json = stateJson()
      ..['lock'] = [
        {'day': '2026-12-16', 'owed': 15},
        {'day': '2026-12-17', 'owed': 130},
        {'day': 7, 'owed': 1},
      ];
    final coach = FakeCoach(state: json);
    await pumpScreen(tester, coach, TodayScreen.new);
    await tester.tap(find.byKey(const ValueKey('ahead')));
    await tester.pumpAndSettle();
    expect(
      find.byTooltip('Play it now for Thu 17 Dec: the lock still wants 130′'),
      findsOneWidget,
    );
  });

  testWidgets('drilled, but the lock wants more: it says so', (tester) async {
    final json = stateJson()
      ..['played'] = {
        '2026-12-16': {'nades': 12},
      }
      ..['lock'] = [
        {'day': '2026-12-16', 'owed': 15},
      ];
    await pumpScreen(tester, FakeCoach(state: json), TodayScreen.new);
    expect(find.text('Drill done, the lock still wants 15′.'), findsOneWidget);
    expect(find.text('0/1 · 15′'), findsOneWidget);
    expect(find.byKey(const ValueKey('phone-drills')), findsOneWidget);
  });

  testWidgets('a day paid by the bank offers only the coming days', (
    tester,
  ) async {
    // kuhy 2026-12-29: "daily limit shows cs2 coach done but the coach"
    tester.view.physicalSize = const Size(1000, 3000);
    addTearDown(tester.view.reset);
    final json = stateJson()
      ..['lock'] = [
        {'day': '2026-12-16', 'owed': 0},
      ];
    final coach = FakeCoach(state: json);
    await pumpScreen(tester, coach, TodayScreen.new);
    expect(find.text('1/1'), findsOneWidget);
    expect(find.textContaining('10′'), findsNothing);
    expect(find.byIcon(Icons.check_circle), findsOneWidget);
    // "dont allow me to do extra drill that day"
    expect(find.text('Drill nades'), findsNothing);
    expect(find.byKey(const ValueKey('start-nades')), findsNothing);
    expect(find.byIcon(Icons.phone_android), findsNothing);
    expect(find.byKey(const ValueKey('phone-drills')), findsNothing);
    await tester.tap(find.byKey(const ValueKey('ahead')));
    await tester.pumpAndSettle();
    expect(find.byIcon(Icons.play_arrow), findsWidgets);
  });

  testWidgets('minutes already played come off the day', (tester) async {
    tester.view.physicalSize = const Size(1000, 3000);
    addTearDown(tester.view.reset);
    final json = stateJson()
      ..['played'] = {
        '2026-12-16': {'dm': 3, 'strafe': 3, 'nades': 3, 'peeks': 3},
        '2026-12-17': {'peeks': 4, 'bad': 'x'},
        '2026-12-18': 'bad',
      };
    final coach = FakeCoach(state: json);
    await pumpScreen(tester, coach, TodayScreen.new);
    expect(find.text('3/10′'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('ahead')));
    await tester.pumpAndSettle();
    // peeks' own minutes this week, the 16th's 3 too, go to its day
    expect(find.textContaining('(7′ played)'), findsOneWidget);
  });

  testWidgets('a day drilled ahead shows done, the lock still owed', (
    tester,
  ) async {
    // kuhy 2026-12-18: Rule DM played for Sunday, still offered at 46′
    tester.view.physicalSize = const Size(1000, 3000);
    addTearDown(tester.view.reset);
    final json = stateJson()
      ..['lock'] = [
        {'day': '2026-12-16', 'owed': 0},
        {'day': '2026-12-17', 'owed': 130},
      ]
      ..['played'] = {
        '2026-12-17': {'peeks': 10},
      };
    (json['sessions'] as List).add({
      'drill': 'peeks',
      'date': '2026-12-16',
      'for': '2026-12-17',
      'value': 3,
      'verified': true,
      '_i': 3,
    });
    final coach = FakeCoach(state: json);
    await pumpScreen(tester, coach, TodayScreen.new);
    await tester.tap(find.byKey(const ValueKey('ahead')));
    await tester.pumpAndSettle();
    expect(find.text('Drill peeks 10/10′ done'), findsOneWidget);
    expect(
      find.descendant(
        of: find.byKey(const ValueKey('ahead-2026-12-17-peeks')),
        matching: find.byIcon(Icons.check_circle),
      ),
      findsOneWidget,
    );
    expect(
      find.byTooltip(
        'Played for Thu 17 Dec: the lock still wants 130′ (any drill)',
      ),
      findsOneWidget,
    );
  });

  testWidgets('the next days play ahead, done on their day', (tester) async {
    tester.view.physicalSize = const Size(1000, 3000);
    addTearDown(tester.view.reset);
    final coach = FakeCoach();
    await pumpScreen(tester, coach, TodayScreen.new);
    await tester.tap(find.byKey(const ValueKey('ahead')));
    await tester.pumpAndSettle();
    expect(find.text('Play ahead'), findsOneWidget);
    expect(find.text('Thu 17 Dec'), findsOneWidget);
    expect(find.text('Tue 22 Dec'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('ahead-2026-12-17-peeks')));
    await tester.pump();
    expect(
      find.textContaining('Starting Drill peeks for Thu 17 Dec'),
      findsOne,
    );
    await settle(tester);
    expect(lastPost(coach), [
      'start',
      {'drill': 'peeks', 'day': '2026-12-17'},
    ]);
  });

  testWidgets('before the start; a rating is logged', (tester) async {
    final coach = FakeCoach(state: stateJson(today: '2026-12-01'));
    await pumpScreen(tester, coach, TodayScreen.new);
    expect(find.text('Starts in 14 d'), findsOneWidget);
    await tester.ensureVisible(find.byTooltip('Log rating'));
    await tester.tap(find.byTooltip('Log rating'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();
    expect(coach.posts, isEmpty);
    for (final bad in ['83909100', '-1', 'NaN']) {
      await tester.tap(find.byTooltip('Log rating'));
      await tester.pumpAndSettle();
      await tester.enterText(find.byKey(const ValueKey('number')), bad);
      await tester.tap(find.text('Save'));
      await tester.pump();
      expect(find.text('A rating is 0 to 40000'), findsOneWidget);
      await settle(tester);
      expect(coach.posts, isEmpty);
    }
    await tester.tap(find.byTooltip('Log rating'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const ValueKey('number')), '9400');
    await tester.tap(find.text('Save'));
    await settle(tester);
    expect(lastPost(coach), [
      'rating',
      {'rating': 9400.0, 'date': '2026-12-01'},
    ]);
  });

  testWidgets('no ratings and no plan weeks', (tester) async {
    final json = stateJson()
      ..['ratings'] = <dynamic>[]
      ..['plan'] = {
        'start_date': '2026-12-15',
        'drills': [drillJson('strafe')],
      };
    await pumpScreen(tester, FakeCoach(state: json), TodayScreen.new);
    expect(find.text('This week'), findsOneWidget);
    expect(find.textContaining('– · plan today'), findsOneWidget);
  });

  testWidgets('the live card finishes and aborts', (tester) async {
    tester.view.physicalSize = const Size(1000, 3000);
    addTearDown(tester.view.reset);
    final coach = FakeCoach(
      state: stateJson(active: liveJson(block: [1, 4])),
    );
    await pumpScreen(tester, coach, TodayScreen.new);
    expect(find.text('Drill strafe · '), findsNothing);
    expect(find.text('Played 2.5 / 8 min · block 1/4'), findsOneWidget);
    expect(find.text('Not verified'), findsOneWidget);
    expect(find.text('2:05'), findsOneWidget);
    expect(find.textContaining('score 12.5'), findsOneWidget);
    final start = tester.widget<IconButton>(
      find.byKey(const ValueKey('start-nades')),
    );
    expect(start.onPressed, isNull);

    await tester.tap(find.text('Finish'));
    await settle(tester);
    expect(lastPost(coach), ['finish', <String, dynamic>{}]);

    coach.postReplies['finish'] = (409, {'error': 'score'});
    await tester.tap(find.text('Finish'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const ValueKey('number')), '14');
    coach.postReplies.remove('finish'); // the short session's rung is kept
    await tester.tap(find.text('Save'));
    await tester.pumpAndSettle();
    expect(find.text('Rung saved, the drill stays open'), findsOneWidget);
    await settle(tester);
    expect(lastPost(coach), [
      'finish',
      {'value': 14.0},
    ]);

    coach.postReplies['finish'] = (409, {'error': 'unverified'});
    await tester.tap(find.text('Finish'));
    await tester.pump();
    expect(find.textContaining('Nothing to credit yet'), findsOneWidget);
    await settle(tester);

    await tester.tap(find.text('Abort'));
    await settle(tester);
    expect(coach.posts.last.$1, 'abort');
  });

  testWidgets('a verified self-scored drill asks for the score', (
    tester,
  ) async {
    final coach = FakeCoach(
      state: stateJson(
        active: liveJson(stage: 'score', verified: true, drill: 'gone'),
      ),
    );
    await pumpScreen(tester, coach, TodayScreen.new);
    expect(find.text('Verified'), findsOneWidget);
    expect(find.textContaining('type your result'), findsOneWidget);
    await tester.tap(find.text('Finish'));
    await tester.pumpAndSettle();
    final field = tester.widget<TextField>(
      find.byKey(const ValueKey('number')),
    );
    expect(field.controller!.text, '12.5'); // measured: he confirms it
    await tester.tap(find.text('Cancel'));
    await settle(tester);
    expect(coach.posts, isEmpty);
  });
}
