import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:fake_async/fake_async.dart';
import 'package:flutter/widgets.dart' show AppLifecycleState;
import 'package:flutter_test/flutter_test.dart';

import '../support/fake_coach.dart';
import '../support/fixtures.dart';
import '../support/offline_kit.dart';

void main() {
  test('loads, polls faster while a drill runs, stops on dispose', () {
    fakeAsync((async) {
      final coach = FakeCoach();
      final store = CoachStore(coach.api);
      var changes = 0;
      store.addListener(() => changes++);
      store.refresh();
      async.flushMicrotasks();
      expect(store.state!.today, '2026-12-16');
      expect(changes, 1);
      async.elapse(const Duration(seconds: 29));
      expect(coach.gets.length, 1);
      coach.state = stateJson(active: liveJson());
      async.elapse(const Duration(seconds: 1));
      expect(coach.gets.length, 2);
      async.elapse(const Duration(seconds: 2));
      expect(coach.gets.length, 3);
      coach.failing.add('/api/app/state');
      async.elapse(const Duration(seconds: 2));
      expect(store.error, contains('down'));
      expect(store.state, isNotNull);
      store.dispose();
      async.elapse(const Duration(minutes: 1));
      expect(coach.gets.length, 3);
    });
  });

  test('off screen it asks nothing, back on screen it asks at once', () {
    fakeAsync((async) {
      final coach = FakeCoach();
      final store = CoachStore(coach.api)..refresh();
      async.flushMicrotasks();
      final shown = coach.gets.length;
      store.onScreen = false;
      async.elapse(const Duration(minutes: 5));
      expect(coach.gets.length, shown);
      store.onScreen = true;
      async.flushMicrotasks();
      expect(coach.gets.length, shown + 1);
      async.elapse(const Duration(seconds: 30));
      expect(coach.gets.length, shown + 2);
      // hidden while a load runs: that load is the last one
      store
        ..refresh()
        ..onScreen = false;
      async.elapse(const Duration(minutes: 5));
      expect(coach.gets.length, shown + 3);
      store.dispose();
    });
  });

  test('a load cut by leaving the screen is not "not reachable"', () {
    fakeAsync((async) {
      final coach = FakeCoach();
      final store = CoachStore(coach.api);
      coach.down = true;
      store
        ..refresh()
        ..onScreen = false;
      async.elapse(const Duration(seconds: 20));
      expect((store.error, store.errorStatus), (null, null));
      // on screen it is told, and asked again soon
      store.onScreen = true;
      async.elapse(const Duration(seconds: 12));
      expect(store.errorStatus, 0);
      coach.down = false;
      async.elapse(const Duration(seconds: 17));
      expect(store.error, isNull);
      // what failed before is no news once he looks again
      coach.down = true;
      store.refresh();
      async.elapse(const Duration(seconds: 12));
      expect(store.errorStatus, 0);
      store.onScreen = false;
      coach.down = false;
      var told = false;
      store
        ..addListener(() => told = store.error == null)
        ..onScreen = true;
      expect(told, isTrue);
      async.flushMicrotasks();
      expect(store.error, isNull);
      store.dispose();
    });
  });

  test('off screen it goes on until what waits is sent', () {
    fakeAsync((async) {
      final coach = FakeCoach()..down = true;
      final store = CoachStore(coach.api, disk: tempDisk())
        ..queue('review', {'match': 'm1'})
        ..refresh();
      async.flushMicrotasks();
      expect(store.pending, 1);
      store.onScreen = false;
      coach.down = false;
      async.elapse(const Duration(seconds: 30));
      expect(store.pending, 0);
      final sent = coach.gets.length;
      async.elapse(const Duration(minutes: 5));
      expect(coach.gets.length, sent);
      store.dispose();
    });
  });

  testWidgets('it follows the app off the screen and back', (tester) async {
    final coach = FakeCoach();
    final store = CoachStore(coach.api)..followScreen();
    addTearDown(store.dispose);
    [
      AppLifecycleState.inactive,
      AppLifecycleState.hidden,
      AppLifecycleState.paused,
    ].forEach(tester.binding.handleAppLifecycleStateChanged);
    expect(store.onScreen, isFalse);
    [
      AppLifecycleState.hidden,
      AppLifecycleState.inactive,
      AppLifecycleState.resumed,
    ].forEach(tester.binding.handleAppLifecycleStateChanged);
    expect(store.onScreen, isTrue);
  });

  test('a refresh after dispose does not notify', () async {
    final coach = FakeCoach();
    final store = CoachStore(coach.api);
    final pending = store.refresh();
    store.dispose();
    await pending;
    expect(store.state, isNotNull);
  });

  test('actions post and reload; failures are rethrown', () async {
    final coach = FakeCoach();
    final store = CoachStore(coach.api);
    await store.act('start', {'drill': 'dm'});
    expect(coach.posts.single.$1, 'start');
    expect(coach.posts.single.$2, {'drill': 'dm'});
    expect(coach.gets, ['/api/app/state']);
    coach.postReplies['abort'] = (409, {'error': 'busy'});
    await expectLater(
      store.act('abort', {}),
      throwsA(isA<CoachApiException>()),
    );
    store.dispose();
  });

  test('radar, images and replays load once, failures again', () async {
    final coach = FakeCoach();
    final store = CoachStore(coach.api);
    final o = await store.overviews();
    expect(o['de_nuke']!.lowerBelow, -495);
    await store.overviews();
    expect(await store.radarImage('de_mirage'), png);
    await store.radarImage('de_mirage');
    final r = await store.replay('m1');
    expect(r.rounds.length, 2);
    await store.replay('m1');
    expect(coach.gets, [
      '/api/radar',
      '/api/radar/de_mirage.png',
      '/api/replay/m1',
    ]);
    coach.failing.add('/api/replay/m2');
    await expectLater(store.replay('m2'), throwsA(isA<CoachApiException>()));
    coach.failing.clear();
    expect((await store.replay('m2')).map, 'de_mirage');
    store.dispose();
  });
}
