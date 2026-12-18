import 'package:cs2_coach/screens/today_screen.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fake_coach.dart';
import '../support/fixtures.dart';
import '../support/harness.dart';

/// A short DM block ends only once he confirms "End block?" (review
/// 1797531901): Finish alone no longer ends it as partial.
Map<String, dynamic> dm(Map<String, dynamic> rules) {
  final live = liveJson(drill: 'dm');
  return live
    ..['evidence'] = <String, dynamic>{
      ...live['evidence'] as Map<String, dynamic>,
      'active_min': 44.2,
      'need_min': 72,
      'rules': rules,
    };
}

void main() {
  testWidgets('a short DM block asks before it ends', (tester) async {
    final coach = FakeCoach(
      state: stateJson(
        active: dm({
          'weekly': {'of': 9, 'played': 5, 'kept': 1},
        }),
      ),
    );
    await pumpScreen(tester, coach, TodayScreen.new);
    await tester.tap(find.text('Finish'));
    await tester.pumpAndSettle();
    expect(find.text('End block?'), findsOneWidget);
    expect(find.text('44/72 min, 5/9 maps'), findsOneWidget);
    await tester.tap(find.text('Cancel'));
    await settle(tester);
    expect(coach.posts, isEmpty);

    await tester.tap(find.text('Finish'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('End block'));
    await settle(tester);
    expect(lastPost(coach), ['finish', <String, dynamic>{}]);
  });

  testWidgets('off the weekly day it counts his 9-minute maps', (
    tester,
  ) async {
    final coach = FakeCoach(
      state: stateJson(
        active: dm({
          'maps': [
            {'min': 10.4},
            {'min': 8.9},
            {'min': 9.0},
          ],
        }),
      ),
    );
    await pumpScreen(tester, coach, TodayScreen.new);
    await tester.tap(find.text('Finish'));
    await tester.pumpAndSettle();
    expect(find.text('44/72 min, 2 maps'), findsOneWidget);
  });
}
