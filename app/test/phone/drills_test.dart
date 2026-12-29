import 'dart:math' as math;

import 'package:cs2_coach/phone/drills.dart';
import 'package:cs2_coach/phone/height_scene.dart';
import 'package:cs2_coach/phone/lineups.dart';
import 'package:cs2_coach/phone/phone_store.dart';
import 'package:cs2_coach/phone/strafe_sim.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/offline_kit.dart';
import '../support/phone_fixtures.dart';

final Map<String, dynamic> _maps =
    lineupsJson()['maps'] as Map<String, dynamic>;

/// Runs right for a second and lets go.
StrafeSim _ran() => StrafeSim()
  ..press(1, 0)
  ..release(1, 1);

void main() {
  test('only the planned drills with a phone version have one', () {
    expect(PhoneDrill.versionOf('xhair'), PhoneDrill.height);
    expect(PhoneDrill.versionOf('spray'), isNull);
  });

  test('strafe: each way to stop, and the shot', () {
    expect(StrafeSim().shoot(1), isNull);
    final right = _ran()..press(-1, 1);
    expect(right.held, {-1});
    final shot = right.shoot(1.1)!;
    expect(shot.right, isTrue);
    expect(shot.text, startsWith('STOPPED'));
    expect(right.shoot(1.1), isNull); // the run is used up
    expect(_ran().shoot(1.01)!.text, startsWith('MOVING'));
    expect(_ran().shoot(1.6)!.text, startsWith('SLID'));
    // held too long he runs the other way; stopped, but late
    expect((_ran()..press(-1, 1)).shoot(1.25)!.right, isFalse);
    final late = _ran()
      ..press(-1, 1)
      ..release(-1, 1.09);
    expect(late.shoot(1.6)!.text, startsWith('LATE'));
    // both keys at once cancel out: he only slides
    final both = StrafeSim()
      ..press(1, 0)
      ..press(-1, 1);
    expect(both.shoot(1.5)!.text, startsWith('SLID'));
  });

  test('strafe: he stands still in the end, at top speed before', () {
    final sim = StrafeSim()
      ..press(1, 0)
      ..to(2);
    expect(sim.speed, closeTo(StrafeSim.top, 10));
    expect(sim.x, greaterThan(200));
    sim
      ..release(1, 2)
      ..to(4);
    expect(sim.idle, isTrue);
  });

  test('height: head, high and low, by the floor he stands on', () {
    const s = HeightScene(400, 24, 50);
    expect(s.start, 74);
    expect(s.judge(29), (true, 'HEAD'));
    expect(s.judge(34), (false, 'HIGH 25 cm'));
    expect(s.judge(0), (false, 'LOW 61 cm'));
    final rng = math.Random(1);
    for (var i = 0; i < 200; i++) {
      final r = HeightScene.random(rng);
      expect(r.judge(r.start).$1, isFalse); // never right from the start
      expect(r.step, inInclusiveRange(-64, 72));
    }
  });

  test("today's minutes survive a restart, yesterday's do not count", () {
    final disk = tempDisk();
    final day = DateTime(2026, 12, 29, 12).millisecondsSinceEpoch / 1000;
    final kept = PhoneDay(disk);
    for (var i = 1; i <= 6; i++) {
      kept.add('strafe', day + i * 20, 20, right: true);
    }
    expect(PhoneDay(disk).minutes('strafe', day + 200), 2);
    expect(PhoneDay(disk).minutes('strafe', day + 86400), 0);
  });

  test('lineups: the drill has its nades, the map thrown on most first', () {
    final book = LineupBook(_maps, PhoneDrill.smokes);
    expect(book.maps, ['de_mirage', 'de_nuke']);
    expect(LineupBook(_maps, PhoneDrill.flashes).maps, ['de_mirage']);
  });

  test('lineups: new ones in order, a missed one back when it is due', () {
    final book = LineupBook(_maps, PhoneDrill.smokes);
    final cards = PhoneCards(null);
    final first = book.next('de_mirage', cards, 0);
    expect((first.id, first.target), ('m1', 'Window Smoke'));
    cards.score('m1', 0, right: false);
    expect(cards.box('m1'), 0);
    expect(book.next('de_mirage', cards, 10, last: first).id, 'm2');
    expect(book.next('de_mirage', cards, 301).id, 'm1');
    cards.score('m1', 301, right: true);
    expect((cards.box('m1'), cards.due('m1')), (1, 901));
    final only = book.next('de_nuke', cards, 0);
    expect(book.next('de_nuke', cards, 0, last: only).id, 'n1');
  });

  test('lineups: the answers never hold a second right one', () {
    final book = LineupBook(_maps, PhoneDrill.smokes);
    final m1 = book.next('de_mirage', PhoneCards(null), 0);
    final ids = {
      for (final l in book.stands('de_mirage', m1, math.Random(1))) l.id,
    };
    expect(ids, {'m1', 'm3', 'm4'}); // m2 makes the same smoke
    expect(book.from('de_mirage', m1, 705, 505)!.id, 'm2');
    expect(book.from('de_mirage', m1, 300, 200), isNull);
    final hows = book.hows('de_mirage', m1, math.Random(1));
    expect(hows.toSet(), hasLength(4));
    expect(hows, contains('jumpthrow'));
  });
}
