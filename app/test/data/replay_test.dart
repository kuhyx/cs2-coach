import 'package:cs2_coach/data/replay.dart';
import 'package:flutter_test/flutter_test.dart';

Map<String, dynamic> _json() => {
  'v': 1,
  'map': 'de_mirage',
  'player': 'me',
  'step_s': 0.5,
  'players': {
    'me': {'name': 'kuhy'},
    'x': <String, dynamic>{},
  },
  'rounds': [
    {
      'round': 1,
      'side': 'T',
      'winner': 'CT',
      'len_s': 2,
      'teams': {'me': 'T', 'x': 'CT'},
      'pos': {
        'me': [
          [0, 0, 10, 350, 100],
          [10, 20, 20, 10, 80],
          null,
        ],
        'x': <dynamic>[],
      },
      'kills': [
        {
          't': 1,
          'killer': 'x',
          'victim': 'me',
          'weapon': 'ak47',
          'hs': true,
          'k': [1, 2],
          'v': null,
        },
      ],
      'nades': [
        {
          't': 0.5,
          'kind': 'smoke',
          'by': 'me',
          'at': [1, 2, 3],
        },
        {'t': 0.5, 'kind': 'he', 'by': 'me', 'at': null},
      ],
      'bomb': [
        {
          't': 1.5,
          'what': 'planted',
          'at': [5, 6],
        },
      ],
    },
    <String, dynamic>{},
  ],
};

void main() {
  test('a replay reads the coach JSON', () {
    final r = Replay.fromJson(_json());
    expect(r.map, 'de_mirage');
    expect(r.player, 'me');
    expect(r.step, 0.5);
    expect(r.names, {'me': 'kuhy', 'x': 'x'});
    final round = r.rounds.first;
    expect(round.number, 1);
    expect(round.side, 'T');
    expect(round.winner, 'CT');
    expect(round.length, 2.0);
    expect(round.teams['x'], 'CT');
    expect(round.pos['me']![2], isNull);
    final kill = round.kills.single;
    expect(
      [kill.t, kill.killer, kill.victim, kill.weapon, kill.hs, kill.k, kill.v],
      [
        1.0,
        'x',
        'me',
        'ak47',
        true,
        [1.0, 2.0],
        null,
      ],
    );
    expect(round.nades.first.at, [1.0, 2.0, 3.0]);
    expect(round.nades.last.at, [0.0, 0.0, 0.0]);
    expect(round.nades.first.kind, 'smoke');
    expect(round.nades.first.by, 'me');
    expect(round.nades.first.t, 0.5);
    expect(round.bomb.single.what, 'planted');
    expect(round.bomb.single.t, 1.5);
    expect(round.bomb.single.at, [5.0, 6.0]);
    final empty = r.rounds.last;
    expect(empty.number, 0);
    expect(empty.pos, isEmpty);
    expect(empty.kills, isEmpty);
    final blank = Replay.fromJson({});
    expect(blank.step, 0.25);
    expect(blank.rounds, isEmpty);
    expect(Kill.fromJson({}).killer, '');
    expect(Nade.fromJson({}).kind, '');
    expect(BombEvent.fromJson({}).what, '');
  });

  test('poses interpolate between samples and stop at death', () {
    final r = Replay.fromJson(_json());
    final round = r.rounds.first;
    final mid = r.poseAt(round, 'me', 0.25)!;
    expect([mid.x, mid.y, mid.z, mid.hp], [5.0, 10.0, 15.0, 90.0]);
    expect(mid.yaw, 360.0);
    expect(r.poseAt(round, 'me', 0)!.x, 0.0);
    expect(r.poseAt(round, 'me', 0.5)!.x, 10.0);
    expect(r.poseAt(round, 'me', 9), isNull);
    expect(r.poseAt(round, 'me', -1)!.x, 0.0);
    expect(r.poseAt(round, 'x', 0), isNull);
    expect(r.poseAt(round, 'nobody', 0), isNull);
    final single = Replay.fromJson({
      'step_s': 1,
      'rounds': [
        {
          'pos': {
            'a': [
              [1, 2, 3, 4, 5],
            ],
          },
        },
      ],
    });
    expect(single.poseAt(single.rounds.first, 'a', 3)!.yaw, 4.0);
    expect(Pose.fromJson([1, 2]), isNull);
    final zero = Replay.fromJson({'step_s': 0, 'rounds': _json()['rounds']});
    expect(zero.poseAt(zero.rounds.first, 'me', 0), isNull);
  });
}
