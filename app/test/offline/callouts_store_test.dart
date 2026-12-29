import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/screens/callouts_screen.dart';
import 'package:cs2_coach/services/callout_store.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../support/fake_coach.dart';
import '../support/harness.dart';
import '../support/offline_kit.dart';

void main() {
  test('offline: the kept quiz is asked, answers wait, then go', () async {
    final coach = FakeCoach();
    final (store, sync) = phoneStore(coach, tempDisk());
    await store.refresh();
    await sync.run();

    coach.down = true;
    await store.refresh();
    var maps = await store.loadCalloutMaps();
    expect((maps.first.known, maps.first.total), (1, 4));
    expect(maps.last.total, 0); // nuke's kept quiz has no names
    await store.answerCallout('de_mirage', 'BombsiteA', right: false);
    await store.answerCallout('de_mirage', 'Palace', right: false);
    expect(store.pending, 2);
    final quiz = await store.loadCalloutQuiz('de_mirage');
    // the new names first, the two just missed after them
    expect(
      [for (final p in quiz['places'] as List) (p as Map)['place']],
      ['Nowhere', 'Underpass', 'BombsiteA', 'Palace'],
    );
    maps = await store.loadCalloutMaps();
    expect(maps.first.known, 0);

    // back, the answers not sent yet: the kept copy still, sent in order
    coach.down = false;
    coach.gets.clear();
    await store.loadCalloutQuiz('de_mirage');
    expect(coach.gets, isEmpty);
    await store.answerCallout('de_mirage', 'Underpass', right: true);
    await store.refresh();
    expect(store.pending, 0);
    expect(
      [for (final p in coach.posts) p.$2['place']],
      ['BombsiteA', 'Palace', 'Underpass'],
    );
  });

  test('a coach gone since the last poll: queued or the kept copy', () async {
    final coach = FakeCoach();
    final (store, _) = phoneStore(coach, tempDisk());
    await store.refresh();
    await store.loadCalloutMaps();
    coach.down = true;
    expect(await store.loadCalloutMaps(), hasLength(2));
    await store.answerCallout('de_nuke', 'Ramp', right: true);
    expect(store.pending, 1);
    await expectLater(
      store.loadCalloutQuiz('de_nuke'),
      throwsA(isA<CoachApiException>()),
    );
  });

  test('a refused answer is not kept for later', () async {
    final coach = FakeCoach()..postReplies['callout'] = (400, {'error': 'x'});
    final (store, _) = phoneStore(coach, tempDisk());
    await expectLater(
      store.answerCallout('de_mirage', 'Palace', right: true),
      throwsA(isA<CoachApiException>()),
    );
    expect(store.pending, 0);
    // with no phone copy (tests, no disk) an unreachable coach is an error
    final bare = CoachStore((FakeCoach()..down = true).api);
    addTearDown(bare.dispose);
    await expectLater(
      bare.answerCallout('de_mirage', 'Palace', right: true),
      throwsA(isA<CoachApiException>()),
    );
  });

  test('a pass fetches a quiz again when its rev changed', () async {
    final coach = FakeCoach();
    final (store, sync) = phoneStore(coach, tempDisk());
    await store.refresh();
    await sync.run();
    coach.gets.clear();
    await sync.run();
    expect(coach.gets, ['/api/callouts']);
    (coach.callouts['maps'] as List).first['rev'] = '4-1';
    coach.gets.clear();
    await sync.run();
    expect(coach.gets, ['/api/callouts', '/api/callouts/de_mirage']);
    // answers waiting: the coach's copy does not know them yet
    coach.postReplies['callout'] = (503, {'error': 'restarting'});
    store.queue('callout', {'map': 'de_mirage'});
    coach.gets.clear();
    await sync.run();
    expect(coach.gets, isEmpty);
  });

  testWidgets('the tab works offline, answer after answer', (tester) async {
    final coach = FakeCoach();
    final disk = tempDisk();
    final (online, sync) = phoneStore(coach, disk);
    await tester.runAsync(() async {
      await online.refresh();
      await sync.run();
    });
    // the app opened again in airplane mode
    coach.down = true;
    final store = CoachStore(coach.api, disk: disk)..restore();
    addTearDown(store.dispose);
    await store.refresh();
    await tester.pumpWidget(host(CalloutsScreen(store)));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Mirage'));
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(OutlinedButton, 'A Site'));
    await tester.pumpAndSettle();
    expect(find.text('Right: A Site'), findsOneWidget);
    expect(find.textContaining('Not saved'), findsNothing);
    await tester.tap(find.text('Next'));
    await tester.pumpAndSettle();
    expect(find.text('Right: A Site'), findsNothing);
    expect(find.textContaining('Tap '), findsOneWidget);
    // the quiz's answer, and its time for the lock
    expect(store.pending, 2);
    await tester.pumpWidget(const SizedBox());
  });
}
