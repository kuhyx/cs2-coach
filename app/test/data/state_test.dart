import 'package:cs2_coach/data/json.dart';
import 'package:cs2_coach/data/live.dart';
import 'package:cs2_coach/data/review.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fixtures.dart';

void main() {
  test('the state reads the coach JSON', () {
    final s = CoachState.fromJson(
      stateJson(active: liveJson(), reviews: [reviewJson()]),
    );
    final p = s.plan;
    expect(p.startDate, '2026-12-15');
    expect(p.cycleWeeks.last.name, 'Game week');
    expect(p.cycleWeeks.last.drillsH, 1.5);
    expect(p.cycleWeeks.last.gamesH, 7.0);
    expect(p.cycleWeeks.last.reviewH, 1.5);
    expect(p.phases.first.months, '1-3');
    expect(p.phases.first.goal, 'g1');
    expect(p.phases.first.target, '9-11k');
    expect(p.milestones, [(0.0, 9000.0), (3.0, 11000.0), (12.0, 15000.0)]);
    expect(p.passStreak, 2);
    final dm = p.drill('dm')!;
    expect(
      [dm.name, dm.how, dm.where, dm.minutes, dm.gate, dm.metric],
      ['Drill dm', 'how dm', 'where dm', 10, 'gate dm', 'm'],
    );
    expect([dm.daily, dm.higher, dm.score, dm.target], [true, true, 'dm', 20]);
    expect(dm.passes(20), isTrue);
    expect(p.drill('strafe')!.passes(11), isFalse);
    expect(p.drill('none'), isNull);
    final first = s.sessions.first;
    expect([first.drill, first.date, first.value], ['dm', '2026-12-15', 22]);
    expect([first.verified, first.map, first.index], [true, 'de_mirage', 0]);
    expect(s.sessions.last.map, '');
    final r = s.ratings.single;
    expect([r.date, r.rating, r.index], ['2026-12-15', 9100, 0]);
    final t = s.matchTargets['adr']!;
    expect([t.target, t.higher, t.label], [80, true, 'ADR']);
    expect(t.gap(60), 0.25);
    final moving = s.matchTargets['moving_first_shots_pct']!;
    expect(moving.gap(30), 1.0);
    // one word on screen; a metric it does not know keeps the coach's name
    expect(moving.label, 'Moving');
    final own = CoachState.fromJson({
      'targets': {
        'match': {
          'new': {'target': 1, 'label': 'New'},
        },
      },
    });
    expect(own.matchTargets['new']!.label, 'New');
    expect(const Target(0, true, '').gap(5), 0.0);
    expect(s.today, '2026-12-16');
    expect(s.active!.drill, 'strafe');
    expect(s.reviews.single.id, '1765');
  });

  test('a match summary reads its metrics and verdict', () {
    final m = CoachState.fromJson(stateJson()).matches.single;
    expect(
      [m.id, m.date, m.map, m.rounds],
      ['m1', '2026-12-15', 'de_mirage', 19],
    );
    expect(m.metric('adr'), 94.1);
    expect(m.metric('nope'), isNull);
    expect(m.summary, 'Mirage, 13-11');
    expect(m.good, ['HS']);
    expect(m.bad, [('moving', 'strafe')]);
    expect(m.flagged, [
      (2, 'TRamp', 'lost opening duel', 'demo_gototick 12615'),
    ]);
    expect(m.deathPlaces, [('B', 3), ('A', 1)]);
    expect(m.clips, [null]);
    final clipped = MatchSummary({
      'flagged_rounds': [
        {'clip': '/api/clip/m1/12615'},
        {'clip': ''},
      ],
    });
    expect(clipped.clips, ['/api/clip/m1/12615', null]);
    final waiting = MatchSummary({
      'flagged_rounds': [
        {'clip_status': 'Gave up after 3 failed recordings.'},
        {'clip_status': ''},
      ],
    });
    expect(waiting.clipStatuses, ['Gave up after 3 failed recordings.', null]);
    final running = MatchSummary({
      'flagged_rounds': [
        {
          'tick': 7,
          'clip_status': 'Waiting',
          'clip_progress': {
            'label': 'Recording clip 1 of 2',
            'done': 3,
            'total': 6,
          },
        },
        {'tick': 9, 'clip': '/api/clip/m1/9'},
      ],
    });
    final at7 = running.clipAt(7);
    expect([at7.clip, at7.status], [null, 'Waiting']);
    expect(
      [at7.progress!.label, at7.progress!.fraction],
      ['Recording clip 1 of 2', 0.5],
    );
    expect(running.clipAt(9).clip, '/api/clip/m1/9');
    expect(running.clipAt(9).progress, isNull);
    expect(running.clipAt(1), (clip: null, status: null, progress: null));
    expect([running.recordingClips, waiting.recordingClips], [true, false]);
    expect(const ClipProgress('x', 9, 6).fraction, 1);
    const blank = MatchSummary({});
    expect([blank.summary, blank.good, blank.bad], ['', <String>[], isEmpty]);
  });

  test('an empty state still reads', () {
    final s = CoachState.fromJson({});
    expect(s.plan.passStreak, 3);
    expect(s.plan.drills, isEmpty);
    expect(s.active, isNull);
    expect(Drill.fromJson({}).higher, isTrue);
  });

  test('live evidence', () {
    final l = Live.fromJson(liveJson(verified: true, askScore: true));
    final e = l.evidence;
    expect(
      [l.drill, l.started, l.target, l.stage],
      ['strafe', 1000, 'de_mirage', 'run'],
    );
    expect(
      [e.elapsed, e.activeMin, e.needMin, e.shots, e.needShots],
      [125, 2.5, 8, 40, 30],
    );
    expect(
      [e.kills, e.cs2, e.gsi, e.onMap, e.okTime, e.okShots],
      [3, true, true, true, false, true],
    );
    expect([e.verified, e.score, e.askScore], [true, 12.5, true]);
    expect(e.shotsLabel, 'Shots');
    expect(const Evidence({'shots_of': 'sprays'}).shotsLabel, 'Sprays');
    expect(const Evidence({'shots_of': ''}).shotsLabel, 'Shots');
    expect(Live.fromJson({'mode': 'dm'}).target, 'dm');
    expect(l.block, '');
    expect(
      Live.fromJson({
        'block': [2, 4],
      }).block,
      '2/4',
    );
  });

  test('reviews read their changes and moments in time order', () {
    final r = Review.fromJson(reviewJson(choice: 'skip'));
    expect(
      [r.id, r.drill, r.date, r.status],
      ['1765', 'strafe', '2026-12-16', 'done'],
    );
    expect([r.hasVideo, r.videoSeconds, r.summary], [true, 600, 'Good stops.']);
    expect(
      [r.right, r.wrong, r.improve],
      [
        ['stops'],
        ['wide swings'],
        ['crosshair'],
      ],
    );
    expect(r.next, ['dm: more reps']);
    final c = r.changes.single;
    expect(
      [c.id, c.drill, c.title, c.why, c.change, c.choice, c.note],
      ['1765-0', 'strafe', 'Shorter', 'tired', '8 min', 'skip', ''],
    );
    expect(r.open, 0);
    expect(Review.fromJson(reviewJson()).open, 1);
    expect(r.moments.map((m) => m.seconds), [10, 30]);
    final pending = Review.fromJson(reviewJson(status: 'pending'));
    expect([pending.summary, pending.changes], ['', isEmpty]);
  });

  test('the practice logs and their targets', () {
    final s = CoachState.fromJson(stateJson());
    final last = s.inputs.last;
    expect([last.date, last.firstShots], ['2026-12-16', 30]);
    expect(last.metric('moving_pct'), 8);
    expect(last.metric('median_stop_to_shot_ms'), isNull);
    expect(s.inputTargets['moving_pct']!.higher, isFalse);
    expect(s.inputTargets['counter_of_moving_stops_pct']!.target, 60);
  });

  test('lenient JSON readers', () {
    expect(num0('x', 2), 2.0);
    expect(numOrNull('x'), isNull);
    expect(int0(null, 4), 4);
    expect(str(null), '');
    expect(obj(1), isEmpty);
    expect(objs([1, <String, dynamic>{}]).length, 1);
    expect(strs('x'), isEmpty);
    expect(strs([1, 'a']), ['1', 'a']);
  });
}
