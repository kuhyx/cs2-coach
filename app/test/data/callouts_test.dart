import 'dart:math' as math;

import 'package:cs2_coach/data/callouts.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fake_coach.dart';

void main() {
  test('the map list reads known, total and due; odd rows get defaults', () {
    final maps = calloutMaps({
      'maps': [
        {'map': 'de_mirage', 'total': 23, 'known': 4, 'due': 2},
        {'map': 'de_nuke'},
        'odd',
      ],
    });
    expect(maps.map((m) => (m.map, m.total, m.known, m.due)), [
      ('de_mirage', 23, 4, 2),
      ('de_nuke', 0, 0, 0),
    ]);
    expect(calloutMaps({}), isEmpty);
  });

  test('a polygon contains its inside and measures to its edge', () {
    final sq = CalloutPoly.fromJson({
      'pts': [
        [0, 0],
        [10, 0],
        [10, 10],
        [0, 10],
        'odd',
      ],
    });
    expect(sq.points, hasLength(4));
    expect(sq.lower, isFalse);
    expect(sq.contains(5, 5), isTrue);
    expect(sq.contains(15, 5), isFalse);
    expect(sq.contains(5, -1), isFalse);
    expect(sq.distance(5, 5), 5);
    expect(sq.distance(13, 14), 5);
    // a corner twice: a zero-length edge
    const dup = CalloutPoly([(0, 0), (0, 0), (4, 0)], lower: true);
    expect(dup.distance(0, 3), 3);
    expect(CalloutPoly.fromJson({'pts': 'odd'}).points, isEmpty);
  });

  test('a place hits a tap inside or within the slack of its edge', () {
    final c = Callout.fromJson({
      'place': 'LongA',
      'name': 'Long A',
      'box': 1,
      'polys': [
        {
          'lower': true,
          'pts': [
            [0, 0],
            [100, 0],
            [100, 100],
            [0, 100],
          ],
        },
        {
          'pts': [
            [500, 500],
            [600, 500],
            [600, 600],
          ],
        },
        {
          'pts': [
            [1, 1],
            [2, 2],
          ],
        },
      ],
    });
    expect(c.polys, hasLength(2));
    expect(c.lower, isTrue);
    expect(c.shown, hasLength(1));
    expect(c.box, 1);
    expect(c.near(50, 50), isTrue);
    expect(c.near(100 + tapSlack, 50), isTrue);
    expect(c.near(100 + tapSlack + 1, 50), isFalse);
    expect(c.near(590, 510), isFalse); // the other floor
    expect(const Callout('x', 'X', []).lower, isFalse);
  });

  test('the quiz asks in order, never the same name twice running', () {
    final q = CalloutQuiz.fromJson(calloutQuizJson());
    expect(q.map, 'de_mirage');
    expect(q.knownAt, 2);
    expect(q.places.map((c) => c.place), ['BombsiteA', 'Palace', 'Underpass']);
    expect(q.known, 1);
    expect(q.hasLower, isTrue);
    expect(q.next(null)!.place, 'BombsiteA');
    expect(q.next('BombsiteA')!.place, 'Palace');
    final one = CalloutQuiz('de_x', [q.places.first]);
    expect(one.next('BombsiteA')!.place, 'BombsiteA');
    expect(const CalloutQuiz('de_x', []).next(null), isNull);
    expect(CalloutQuiz.fromJson({}).knownAt, 2);
  });

  test('the choices are the right name and three others, shuffled', () {
    final q = CalloutQuiz.fromJson(calloutQuizJson());
    final c = q.places.first;
    final names = q.choices(c, math.Random(1));
    expect(names, hasLength(3)); // only two other names on this map
    expect(names.toSet(), {'A Site', 'Palace', 'Underpass'});
    final many = CalloutQuiz('de_x', [
      for (var i = 0; i < 8; i++)
        Callout('p$i', 'Name $i', const [
          CalloutPoly([(0, 0), (1, 0), (1, 1)]),
        ]),
    ]);
    final four = many.choices(many.places[5], math.Random(2));
    expect(four, hasLength(4));
    expect(four, contains('Name 5'));
    expect(four.toSet(), hasLength(4));
  });

  test('a tap names the place under it on that floor', () {
    final q = CalloutQuiz.fromJson(calloutQuizJson());
    expect(q.at(200, 200, lower: false)!.place, 'BombsiteA');
    expect(q.at(480, 420, lower: true)!.place, 'Underpass');
    expect(q.at(480, 420, lower: false), isNull);
  });

  Map<String, dynamic> place(Map<String, dynamic> quiz, String id) =>
      (quiz['places'] as List).cast<Map<String, dynamic>>().firstWhere(
        (p) => p['place'] == id,
      );
  List<Object?> order(Map<String, dynamic> quiz) => [
    for (final p in quiz['places'] as List) (p as Map)['place'],
  ];

  test('due names first, then the most met new ones, then the rest', () {
    final quiz = {
      'places': [
        {'place': 'later2', 'name': 'b', 'due': 300},
        {'place': 'newB', 'name': 'B', 'seen': 1},
        {'place': 'due', 'name': 'x', 'due': 50},
        {'place': 'newA', 'name': 'A', 'seen': 1},
        {'place': 'met', 'name': 'z', 'seen': 7},
        {'place': 'later1', 'name': 'c', 'due': 200},
        {'place': 'due0', 'name': 'y', 'due': 10},
      ],
    };
    expect(order(ordered(quiz, 100)), [
      'due0',
      'due',
      'met',
      'newA',
      'newB',
      'later1',
      'later2',
    ]);
  });

  test('an answer on the kept quiz is scored as the coach scores it', () {
    var quiz = calloutQuizJson();
    quiz = answered(quiz, 'BombsiteA', right: true, at: 1000);
    var a = place(quiz, 'BombsiteA');
    expect((a['box'], a['due'], a['right'], a['known']), (1, 1600, 1, false));
    expect(quiz['rev'], '4-1-pl');
    // early: counted, no step up
    quiz = answered(quiz, 'BombsiteA', right: true, at: 1100);
    a = place(quiz, 'BombsiteA');
    expect((a['box'], a['due'], a['right']), (1, 1600, 2));
    quiz = answered(quiz, 'BombsiteA', right: true, at: 1700);
    a = place(quiz, 'BombsiteA');
    expect((a['box'], a['due'], a['known']), (2, 1700 + 86400, true));
    quiz = answered(quiz, 'BombsiteA', right: false, at: 2000);
    a = place(quiz, 'BombsiteA');
    expect((a['box'], a['due'], a['wrong'], a['known']), (0, 2300, 1, false));
    expect(quiz['rev'], '4-4-pl');
    // a coach that sent no intervals: due again at once
    final bare = answered(
      {...quiz, 'intervals': null},
      'Palace',
      right: true,
      at: 5,
    );
    expect(place(bare, 'Palace')['due'], 5);
  });

  test('the kept quiz counts a map known and due', () {
    const map = CalloutMap('de_mirage', 9, 9, 9, rev: 'r');
    final quiz = answered(calloutQuizJson(), 'Palace', right: false, at: 0);
    final now = map.counted(quiz, 1000);
    expect((now.total, now.known, now.due, now.rev), (4, 0, 1, 'r'));
  });
}
