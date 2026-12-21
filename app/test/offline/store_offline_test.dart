import 'dart:typed_data';

import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/offline/outbox.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fake_coach.dart';
import '../support/fixtures.dart';
import '../support/offline_kit.dart';

void main() {
  test('the state is kept, and shown first on the next start', () async {
    final coach = FakeCoach(state: stateJson(active: liveJson()));
    final disk = tempDisk();
    final first = CoachStore(coach.api, disk: disk);
    addTearDown(first.dispose);
    await first.refresh();
    await first.refresh(); // the same state again: nothing to write
    expect(first.state!.active, isNotNull);
    expect(first.lastSync, isNotNull);

    coach.down = true;
    final second = CoachStore(coach.api, disk: disk)..restore();
    addTearDown(second.dispose);
    expect(second.state!.today, '2026-12-16');
    expect(second.state!.active, isNull); // nothing runs without the coach
    expect(second.lastSync, isNotNull);
    await second.refresh();
    expect(second.error, contains('not reachable'));
    expect(second.state, isNotNull);
  });

  test('nothing kept: nothing to show', () {
    final disk = tempDisk();
    final store = CoachStore(FakeCoach().api, disk: disk)..restore();
    addTearDown(store.dispose);
    expect(store.state, isNull);
    expect(store.lastSync, isNull);
    expect(() => CoachStore(FakeCoach().api).restore(), returnsNormally);
  });

  test(
    'a review done offline waits and goes with its day and minutes',
    () async {
      final coach = FakeCoach()..down = true;
      final disk = tempDisk();
      final store = CoachStore(coach.api, disk: disk);
      addTearDown(store.dispose);
      var told = 0;
      store.addListener(() => told++);
      final body = {'match': 'm1', 'seconds': 540, 'date': '2026-12-15'};
      await expectLater(
        store.act('review', body),
        throwsA(isA<QueuedAction>()),
      );
      await expectLater(
        store.act('rating', {'rating': 9300}),
        throwsA(isA<QueuedAction>()),
      );
      expect(store.pending, 2);
      expect(told, 2);

      // killed and reopened while offline: it is still waiting
      final reopened = CoachStore(coach.api, disk: disk);
      addTearDown(reopened.dispose);
      expect(reopened.pending, 2);

      coach.down = false;
      await reopened.refresh();
      expect(reopened.pending, 0);
      final review = coach.posts.firstWhere((p) => p.$1 == 'review').$2;
      expect(review['seconds'], 540);
      expect(review['date'], '2026-12-15');
      expect(review['uid'], isNotNull);
      expect(coach.gets.where((g) => g == '/api/app/state'), hasLength(2));
    },
  );

  test('what needs the coach now is not kept for later', () async {
    final coach = FakeCoach()..down = true;
    final store = CoachStore(coach.api, disk: tempDisk());
    addTearDown(store.dispose);
    await expectLater(
      store.act('start', {'drill': 'dm'}),
      throwsA(
        isA<CoachApiException>().having(
          (e) => e is QueuedAction,
          'queued',
          isFalse,
        ),
      ),
    );
    coach.down = false;
    coach.postReplies['review'] = (409, {'error': 'refused'});
    await expectLater(
      store.act('review', {}),
      throwsA(isA<CoachApiException>()),
    );
    expect(store.pending, 0);
    final bare = CoachStore(coach.api);
    addTearDown(bare.dispose);
    coach.down = true;
    await expectLater(
      bare.act('review', {}),
      throwsA(
        isA<CoachApiException>().having(
          (e) => e is QueuedAction,
          'queued',
          isFalse,
        ),
      ),
    );
    expect(bare.pending, 0);
  });

  test(
    'map data and texts come from the phone when the coach is gone',
    () async {
      final coach = richCoach();
      final disk = tempDisk();
      final online = CoachStore(coach.api, disk: disk);
      addTearDown(online.dispose);
      await online.refresh();
      expect((await online.overviews()).keys, contains('de_mirage'));
      final image = await online.radarImage('de_mirage');
      await online.replay('m1');
      expect(await online.changeBody('abc'), 'the whole message');

      coach.down = true;
      final offline = CoachStore(coach.api, disk: disk)..restore();
      addTearDown(offline.dispose);
      await offline.refresh();
      expect(offline.error, isNotNull);
      coach.gets.clear();
      expect((await offline.overviews()).keys, contains('de_nuke'));
      expect(await offline.radarImage('de_mirage'), image);
      expect((await offline.replay('m1')).rounds, isNotEmpty);
      expect(await offline.changeBody('abc'), 'the whole message');
      expect(coach.gets, isEmpty);
      // never fetched: nothing to show
      await expectLater(
        offline.radarImage('de_dust2'),
        throwsA(isA<CoachApiException>()),
      );
      await expectLater(
        offline.changeBody('zzz'),
        throwsA(isA<CoachApiException>()),
      );
    },
  );

  test('a failing answer falls back on the copy', () async {
    final coach = richCoach();
    final disk = tempDisk();
    final store = CoachStore(coach.api, disk: disk);
    addTearDown(store.dispose);
    await store.refresh();
    await store.overviews();
    await store.radarImage('de_mirage');
    final fresh = CoachStore(coach.api, disk: disk);
    addTearDown(fresh.dispose);
    await fresh.refresh();
    coach.failing.addAll(['/api/radar', '/api/radar/de_mirage.png']);
    expect(await fresh.overviews(), isNotEmpty);
    expect(await fresh.radarImage('de_mirage'), isNotEmpty);
  });

  test('videos and clips play from the phone once they are there', () async {
    final coach = richCoach();
    final disk = tempDisk();
    final store = CoachStore(coach.api, disk: disk);
    addTearDown(store.dispose);
    var video = store.videoSource('1765');
    expect(video.uri.toString(), 'http://pc:8765/api/video/1765');
    expect(video.headers, {'X-CS2C-App': 't'});
    disk.writeBytes('videos/1765.mp4', Uint8List.fromList([1]));
    disk.writeBytes('clips/m1_12615.mp4', Uint8List.fromList([1]));
    video = store.videoSource('1765');
    expect(video.uri.scheme, 'file');
    expect(video.headers, isEmpty);
    expect(store.clipSource('/api/clip/m1/12615').uri.scheme, 'file');
    expect(store.clipSource('/api/clip/m1/9').uri.host, 'pc');
    final bare = CoachStore(coach.api);
    addTearDown(bare.dispose);
    expect(bare.videoSource('1765').uri.scheme, 'http');
  });
}
