import 'dart:io';

import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/offline/sync.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/offline_kit.dart';

void main() {
  test('holds the map data, replays, change texts, clips and videos', () async {
    final coach = richCoach();
    final disk = tempDisk();
    final (store, sync) = phoneStore(coach, disk);
    await store.refresh();
    await sync.run();
    expect(disk.has('radar.json'), isTrue);
    expect(disk.has('radar/de_mirage.png'), isTrue);
    expect(disk.has('radar/de_nuke_lower.png'), isTrue);
    expect(disk.has('replay/m1.json'), isTrue);
    expect(disk.has('change/abc.json'), isTrue);
    expect(disk.readBytes('clips/m1_12615.mp4'), hasLength(40));
    expect(disk.readBytes('videos/1764.mp4'), hasLength(60));
    expect(disk.readBytes('videos/1765.mp4'), hasLength(80));
    expect(disk.has('state.json'), isTrue);
    expect(disk.has('callouts/de_mirage.json'), isTrue);
    expect(disk.has('gamefacts.json'), isTrue);
    expect(disk.has('lineups.json'), isTrue);
    // the second pass asks for nothing it holds, only for the callouts' revs
    coach.gets.clear();
    final before = coach.posts.length;
    await sync.run();
    expect(coach.gets, ['/api/callouts']);
    expect(coach.posts.length, before);
    expect(sync.running, isFalse);
  });

  test('a pass already running is not started twice', () async {
    final (_, sync) = phoneStore(richCoach(), tempDisk());
    final first = sync.run();
    expect(sync.running, isTrue);
    await sync.run();
    await first;
  });

  test('a pass with no state does nothing', () async {
    final coach = richCoach();
    final (_, sync) = phoneStore(coach, tempDisk());
    await sync.run();
    expect(coach.gets, isEmpty);
  });

  test('a cut-off download continues where it stopped', () async {
    final coach = richCoach();
    final disk = tempDisk();
    final (store, sync) = phoneStore(coach, disk);
    await store.refresh();
    disk.partOf('videos/1765.mp4').writeAsBytesSync(List.filled(30, 2));
    await sync.run();
    expect(disk.readBytes('videos/1765.mp4'), hasLength(80));
    // a part that is the whole file already (the rename was lost)
    disk.remove('videos/1764.mp4');
    disk.partOf('videos/1764.mp4').writeAsBytesSync(List.filled(60, 1));
    await sync.run();
    expect(disk.readBytes('videos/1764.mp4'), hasLength(60));
  });

  test('a copy the coach still makes is asked for again later', () async {
    final coach = richCoach()..preparing.add('/api/phonevideo/1765');
    final disk = tempDisk();
    final (store, sync) = phoneStore(coach, disk);
    await store.refresh();
    await sync.run();
    expect(disk.has('videos/1764.mp4'), isTrue);
    expect(disk.has('videos/1765.mp4'), isFalse);
    coach.preparing.clear();
    await sync.run();
    expect(disk.has('videos/1765.mp4'), isTrue);
  });

  test('no coach, no pass: it stops at the first unreachable call', () async {
    final coach = richCoach();
    final disk = tempDisk();
    final (store, sync) = phoneStore(coach, disk);
    await store.refresh();
    coach.down = true;
    await sync.run();
    expect(disk.has('videos/1764.mp4'), isFalse);
    expect(disk.has('radar.json'), isFalse);
  });

  test('a download that breaks off keeps what came and says offline', () async {
    final coach = richCoach();
    final disk = tempDisk();
    final (store, sync) = phoneStore(coach, disk);
    await store.refresh();
    coach.phone.remove('/api/phonevideo/1764');
    await sync.run();
    expect(disk.has('videos/1764.mp4'), isFalse);
    expect(disk.has('videos/1765.mp4'), isTrue);
  });

  test('videos wait for Wi-Fi unless mobile data is allowed', () async {
    final coach = richCoach();
    final disk = tempDisk();
    final (store, sync) = phoneStore(coach, disk, wifi: false);
    await store.refresh();
    await sync.run();
    expect(disk.has('radar.json'), isTrue);
    expect(disk.has('videos/1765.mp4'), isFalse);
    expect(disk.has('clips/m1_12615.mp4'), isFalse);
    expect(sync.mobileVideos, isFalse);
    var changed = 0;
    sync.addListener(() => changed++);
    sync.mobileVideos = true;
    expect(sync.mobileVideos, isTrue);
    await sync.run();
    expect(disk.has('videos/1765.mp4'), isTrue);
    sync.mobileVideos = false;
    expect(sync.mobileVideos, isFalse);
    expect(changed, greaterThan(2));
  });

  test('the desktop plays the PC originals, it keeps no video copy', () async {
    final coach = richCoach();
    final disk = tempDisk();
    final (store, sync) = phoneStore(coach, disk);
    store.api.config = const CoachConfig(
      baseUrl: 'http://127.0.0.1:8765',
      token: 't',
    );
    await store.refresh();
    await sync.run();
    expect(disk.has('radar.json'), isTrue);
    expect(disk.count('videos'), 0);
  });

  test('clip names', () {
    expect(clipFile('/api/clip/m1/12615'), 'clips/m1_12615.mp4');
  });

  test('the network is read from the interfaces', () async {
    expect(await systemOnWifi(), isA<bool>());
    expect(
      await systemOnWifi(list: () async => throw const SocketException('x')),
      isFalse,
    );
  });
}
