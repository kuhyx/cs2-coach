/// Fetches, after every good load, what the phone needs to work without the
/// coach: the map data, the replays, the change texts, the callout quizzes,
/// the round clips and the session videos (kuhy, 2026-12-21: "it should hold
/// ALL the data, video, reviews, map data, planned drills etc").
///
/// The state itself, the radar, the replays and the change texts are kept by
/// [CoachStore] as it fetches them; this asks for each of them once, and
/// downloads the videos, which are the phone-sized copies the coach makes
/// (coach.phonevideo, none over 10 MB). A download that is cut off continues
/// where it stopped; a copy the coach still makes ("preparing") is asked for
/// again on the next pass.
library;

import 'dart:io';

import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/data/round_clips.dart';
import 'package:cs2_coach/offline/disk.dart';
import 'package:cs2_coach/phone/phone_store.dart';
import 'package:cs2_coach/services/callout_store.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:material_ui/material_ui.dart';

/// The file of the round clip at the coach's path [clip]
/// (`/api/clip/<match>/<tick>`).
String clipFile(String clip) {
  final p = clip.split('/');
  return 'clips/${p[p.length - 2]}_${p.last}.mp4';
}

/// Whether the phone is on Wi-Fi or a cable (a mobile connection's interfaces
/// are named differently), so a video does not use up the mobile data.
Future<bool> systemOnWifi({
  Future<List<NetworkInterface>> Function() list = NetworkInterface.list,
}) async {
  try {
    return (await list()).any(
      (i) => RegExp('^(wlan|wifi|wl|eth|en)').hasMatch(i.name),
    );
  } on SocketException {
    return false;
  }
}

/// The offline copy's fetcher.
class OfflineSync extends ChangeNotifier {
  /// A fetcher for [store]'s coach into [disk]; [onWifi] tells the network.
  new(this.store, this.disk, {Future<bool> Function()? onWifi})
    : _onWifi = onWifi ?? systemOnWifi;

  /// The coach and its state.
  final CoachStore store;

  /// The phone's files.
  final OfflineDisk disk;
  final Future<bool> Function() _onWifi;
  static const _mobileFlag = 'mobile_videos';
  Future<void>? _current;
  bool _down = false;
  bool _phoneKept = false;

  /// Whether a pass runs now.
  bool get running => _current != null;

  /// Whether videos may use mobile data (off until he allows it).
  bool get mobileVideos => disk.has(_mobileFlag);
  set mobileVideos(bool on) {
    if (on) {
      disk.writeText(_mobileFlag, '1');
    } else {
      disk.remove(_mobileFlag);
    }
    notifyListeners();
  }

  /// One pass over everything the coach has; skips what the phone holds. A
  /// call while a pass runs waits for that pass.
  Future<void> run() => _current ??= _go();

  Future<void> _go() async {
    _down = false;
    notifyListeners();
    try {
      await _pass();
    } finally {
      _current = null;
      notifyListeners();
    }
  }

  Future<void> _pass() async {
    final st = store.state;
    if (st == null) return;
    await _try(() async {
      for (final MapEntry(:key, :value) in (await store.overviews()).entries) {
        await _try(() => store.radarImage(key));
        if (value.lowerBelow != null) {
          await _try(() => store.radarImage('${key}_lower'));
        }
      }
    });
    for (final m in st.matches) {
      await _try(() => store.replay(m.id));
    }
    for (final c in store.changes.values) {
      for (final i in c.items) {
        if (!disk.has('change/${i.sha}.json')) {
          await _try(() => store.changeBody(i.sha));
        }
      }
    }
    await store.keepCallouts(_try);
    // the drills' data changes with a game update: once an app run is enough
    if (!_phoneKept) {
      await store.keepPhone(_try);
      _phoneKept = !_down;
    }
    if (!await _mediaAllowed()) return;
    for (final m in st.matches) {
      for (final clip in m.clips.nonNulls) {
        await _fetch(
          clip.replaceFirst('/api/clip/', '/api/phoneclip/'),
          clipFile(clip),
        );
      }
    }
    final newest = [...st.reviews.where((r) => r.hasVideo)]
      ..sort((a, b) => b.date.compareTo(a.date));
    for (final r in newest) {
      await _fetch(store.api.phoneVideo(r.id), 'videos/${r.id}.mp4');
    }
  }

  /// Not on the PC itself (the desktop plays the originals from 127.0.0.1),
  /// and not on mobile data unless he allowed it.
  Future<bool> _mediaAllowed() async {
    final host = store.api.config.url('/').host;
    if (host == '127.0.0.1' || host == 'localhost') return false;
    return mobileVideos || await _onWifi();
  }

  Future<void> _fetch(String path, String name) => _try(() async {
    if (disk.has(name)) return;
    final part = disk.partOf(name);
    await store.api.download(path, part);
    disk.adopt(part, name);
    notifyListeners();
  });

  /// Runs [step] unless the coach was found out of reach; a refusal (the copy
  /// is not made yet, the file is gone) skips just that one.
  Future<void> _try(Future<void> Function() step) async {
    if (_down) return;
    try {
      await step();
    } on CoachApiException catch (e) {
      _down = e.status == 0;
    }
  }
}
