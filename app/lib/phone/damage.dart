/// The damage and falloff drill's questions, from the game's own gun numbers
/// (/api/gamefacts): damage x falloff^(distance / 500 units), the head's own
/// factor, and half the armor ratio where the armor covers.
library;

import 'dart:math' as math;

import 'package:cs2_coach/data/json.dart';
import 'package:cs2_coach/phone/question.dart';

/// One meter in game units.
const unitsPerM = 39.37;

/// What [gun] does at [m] meters: to the chest, or to the [head]; [armor]
/// means a vest and a helmet.
double damageOf(
  Map<String, dynamic> gun,
  double m, {
  bool head = false,
  bool armor = true,
}) =>
    num0(gun['damage']) *
    math.pow(num0(gun['falloff']), m * unitsPerM / 500) *
    (head ? num0(gun['head']) : 1) *
    (armor ? math.min(1, num0(gun['armor']) / 2) : 1);

/// The guns, and questions about them.
class Damage {
  /// Questions over [facts], picked by [rng].
  new(Map<String, dynamic> facts, this.rng)
    : _guns = [
        for (final id in _known)
          ...objs(facts['guns']).where((g) => g['id'] == id),
      ];

  /// The guns met most, the first twice as often as the rest.
  static const _known = [
    'ak47', 'm4a1', 'm4a1_silencer', 'awp', 'deagle', 'glock', //
    'usp_silencer', 'galilar', 'famas', 'mp9', 'mac10', 'ssg08', 'p250',
    'tec9', 'fiveseven', 'ump45', 'mp7', 'p90', 'aug', 'sg556',
  ];

  /// Picks the questions.
  final math.Random rng;
  final List<Map<String, dynamic>> _guns;

  Map<String, dynamic> get _gun {
    final top = rng.nextBool() ? math.min(7, _guns.length) : _guns.length;
    return _guns[rng.nextInt(top)];
  }

  int get _m => const [5, 10, 20, 30][rng.nextInt(4)];

  /// A question; one with no clear answer for its gun is made up again.
  Question ask() {
    final kinds = [_hit, _head, _shots, _better, _reach, _lost];
    while (true) {
      final q = kinds[rng.nextInt(kinds.length)]();
      if (q != null) return q;
    }
  }

  Question _hit() {
    final (g, m) = (_gun, _m);
    final v = damageOf(g, m.toDouble()).floor();
    return Question.number(
      '${g['name']}, chest with a vest, $m m: how much damage?',
      v,
      [
        for (final f in const [0.6, 0.78, 1.25, 1.5]) (v * f).round(),
      ],
      'It does $v there.',
      rng,
      (v) => '$v',
    );
  }

  Question? _head() {
    final (g, m, armor) = (_gun, _m, rng.nextInt(3) > 0);
    final v = damageOf(g, m.toDouble(), head: true, armor: armor);
    if (v > 97 && v < 103) return null;
    return Question.yesNo(
      '${g['name']}, one headshot ${armor ? 'on a helmet' : 'without a helmet'}'
          ', $m m: is he dead?',
      'It does ${v.floor()} of the 100 it needs.',
      yes: v >= 100,
    );
  }

  Question? _shots() {
    final (g, m) = (_gun, _m);
    final v = damageOf(g, m.toDouble());
    final n = (100 / v).ceil();
    if (n != (100 / v.floor()).ceil()) return null;
    return Question.number(
      '${g['name']}, chest with a vest, $m m: how many hits kill?',
      n,
      [
        for (final d in const [-2, -1, 1, 2]) math.max(1, n + d),
      ],
      'Each hit does ${v.floor()}.',
      rng,
      (v) => '$v',
    );
  }

  Question? _better() {
    final (a, b, m) = (_gun, _gun, _m);
    final (va, vb) = (damageOf(a, m.toDouble()), damageOf(b, m.toDouble()));
    if ((va - vb).abs() < 4) return null;
    return Question(
      'Which does more to a chest with a vest at $m m?',
      ['${a['name']}', '${b['name']}'],
      va > vb ? 0 : 1,
      'The ${a['name']} does ${va.floor()}, the ${b['name']} ${vb.floor()}.',
    );
  }

  Question? _reach() {
    final (g, armor) = (_gun, rng.nextBool());
    final near = damageOf(g, 0, head: true, armor: armor);
    if (near < 103) return null;
    final m = math.log(100 / near) / math.log(num0(g['falloff']));
    final right = (m * 500 / unitsPerM).round();
    if (right > 80) return null;
    return Question.number(
      'Up to how far does one ${g['name']} headshot kill '
          '${armor ? 'through a helmet' : 'without a helmet'}?',
      right,
      [
        for (final f in const [0.4, 0.65, 1.5, 2.2]) (right * f).round(),
      ],
      'Its ${near.floor()} falls to 100 at $right m.',
      rng,
      (v) => '$v m',
    );
  }

  Question _lost() {
    final (g, m) = (_gun, _m);
    final left = math.pow(num0(g['falloff']), m * unitsPerM / 500);
    final right = (100 * (1 - left)).round();
    return Question.number(
      'How much of its damage has the ${g['name']} lost at $m m?',
      right,
      const [1, 4, 9, 16, 25, 36, 50].where((v) => (v - right).abs() > 2),
      'It loses $right % over $m m.',
      rng,
      (v) => '$v %',
    );
  }
}
