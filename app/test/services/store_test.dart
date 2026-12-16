import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:fake_async/fake_async.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fake_coach.dart';
import '../support/fixtures.dart';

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
