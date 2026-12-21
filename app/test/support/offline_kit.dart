import 'dart:io';

import 'package:cs2_coach/offline/disk.dart';
import 'package:cs2_coach/offline/sync.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:flutter_test/flutter_test.dart';

import 'fake_coach.dart';
import 'fixtures.dart';

/// A fresh phone folder, removed after the test.
OfflineDisk tempDisk() {
  final dir = Directory.systemTemp.createTempSync('cs2c-offline');
  addTearDown(() => dir.deleteSync(recursive: true));
  return OfflineDisk(Directory('${dir.path}/offline'));
}

/// A coach whose state has what the phone keeps: a recorded round clip, a
/// review with a video and a change to rate.
FakeCoach richCoach() {
  final matches = [
    {
      ...(stateJson()['matches'] as List).first as Map<String, dynamic>,
      'flagged_rounds': [
        {'round': 2, 'tick': 12615, 'clip': '/api/clip/m1/12615'},
        {'round': 3, 'tick': 14000},
      ],
    },
  ];
  final state =
      stateJson(
          matches: matches,
          reviews: [
            reviewJson(id: '1764'),
            reviewJson(id: '1765'),
          ],
        )
        ..['changes'] = {
          'dm': {
            'since': '2026-12-10',
            'items': [
              {'sha': 'abc', 'title': 'Shorter', 'date': '2026-12-12'},
            ],
          },
        };
  return FakeCoach(state: state)
    ..bodies['abc'] = 'the whole message'
    ..phone['/api/phoneclip/m1/12615'] = List.filled(40, 7)
    ..phone['/api/phonevideo/1764'] = List.filled(60, 1)
    ..phone['/api/phonevideo/1765'] = List.filled(80, 2);
}

/// A store over [coach] with a [disk] and a fetcher on Wi-Fi.
(CoachStore, OfflineSync) phoneStore(
  FakeCoach coach,
  OfflineDisk disk, {
  bool wifi = true,
}) {
  final store = CoachStore(coach.api, disk: disk);
  final sync = OfflineSync(store, disk, onWifi: () async => wifi);
  store.sync = sync;
  addTearDown(store.dispose);
  return (store, sync);
}
