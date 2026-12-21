import 'dart:math';

import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/offline/outbox.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fake_coach.dart';
import '../support/offline_kit.dart';

void main() {
  test('what waits survives a restart, in order', () {
    final disk = tempDisk();
    Outbox(disk)
      ..add('review', {'seconds': 90, 'date': '2026-12-15'})
      ..add('suggestion', {'id': 'x'});
    final again = Outbox(disk);
    expect(again.length, 2);
    expect(Outbox(tempDisk()).length, 0);
  });

  test('only reviews and ratings get an id the coach counts them by', () {
    final box = Outbox(tempDisk());
    final review = box.stamped('review', {'seconds': 1});
    expect(review['uid'], isNotNull);
    expect(box.stamped('review', review)['uid'], review['uid']);
    expect(box.stamped('rating', {})['uid'], isNotNull);
    expect(box.stamped('suggestion', {}).containsKey('uid'), isFalse);
    expect(newUid(Random(1)), isNot(newUid(Random(2))));
    expect(newUid(), isNotEmpty);
  });

  test(
    'sends oldest first and keeps the rest when the coach is gone',
    () async {
      final coach = FakeCoach();
      final box = Outbox(tempDisk())
        ..add('review', {'n': 1})
        ..add('rating', {'n': 2})
        ..add('suggestion', {'n': 3});
      coach.down = true;
      expect(await box.flush(coach.api), 0);
      expect(box.length, 3);
      coach.down = false;
      coach.postReplies['rating'] = (409, {'error': 'refused'});
      expect(await box.flush(coach.api), 2);
      expect(box.length, 0);
      expect(
        [for (final p in coach.posts) p.$1],
        ['review', 'rating', 'suggestion'],
      );
    },
  );

  test('a coach restarting (503) keeps it, an error drops it', () async {
    final coach = FakeCoach();
    final box = Outbox(tempDisk())..add('review', {'n': 1});
    coach.postReplies['review'] = (503, {'error': 'restart'});
    final api = coach.impatient;
    expect(await box.flush(api), 0);
    expect(box.length, 1);
    coach.postReplies['review'] = (500, {'error': 'boom'});
    expect(await box.flush(api), 0);
    expect(box.length, 0);
  });

  test('the queued note', () {
    expect(const QueuedAction().toString(), contains('Saved on this phone'));
    expect(undelivered(const CoachApiException(0, 'x')), isTrue);
    expect(undelivered(const CoachApiException(404, 'x')), isFalse);
  });
}
