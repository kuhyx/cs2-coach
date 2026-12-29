/// The economy drill's questions, from the game's own prices and money rules
/// (/api/gamefacts). None depends on the money for a teammate's kills, which
/// the rules' file does not have.
library;

import 'dart:math' as math;

import 'package:cs2_coach/data/json.dart';
import 'package:cs2_coach/phone/question.dart';

/// 3400 as $3400.
String dollars(int v) => '\$$v';

/// The money rules, and questions about them.
class Economy {
  /// Questions over [facts], picked by [rng].
  new(Map<String, dynamic> facts, this.rng)
    : _cash = obj(facts['cash']),
      _items = obj(facts['items']),
      _guns = [
        for (final g in objs(facts['guns']))
          if (_known.contains(g['id'])) g,
      ];

  /// The guns that are bought in a match.
  static const _known = {
    'ak47', 'm4a1', 'm4a1_silencer', 'awp', 'ssg08', 'aug', 'sg556', 'famas', //
    'galilar', 'mp9', 'mac10', 'mp7', 'ump45', 'p90', 'xm1014', 'mag7',
    'p250', 'fiveseven', 'tec9', 'deagle', 'elite',
  };
  static const _full = {'ak47', 'm4a1', 'm4a1_silencer', 'awp', 'galilar'};

  /// Picks the questions.
  final math.Random rng;
  final Map<String, dynamic> _cash;
  final Map<String, dynamic> _items;
  final List<Map<String, dynamic>> _guns;

  T _one<T>(List<T> l) => l[rng.nextInt(l.length)];
  int _rule(String name) => int0(_cash[name]);
  int get _step => _rule('team_loser_bonus_consecutive_rounds');

  /// What the [k]th loss in a row since the half's start pays.
  int lossBonus(int k) => _rule('team_loser_bonus') + _step * math.min(k, 4);

  /// A question.
  Question ask() => _one([
    _loss,
    _loss,
    _win,
    _defused,
    _award,
    _price,
    _buy,
    _saving,
    _saving,
  ])();

  Question _money(String text, int right, Iterable<int> others, String why) =>
      Question.number(text, right, others, why, rng, dollars);

  Question _loss() {
    final k = 1 + rng.nextInt(5);
    return _money(
      k == 1
          ? 'You lose the first round of the half: what does each of you get?'
          : 'You lose the first $k rounds of the half: what does each of you '
                'get for the last one?',
      lossBonus(k),
      [for (var i = 0; i < 5; i++) lossBonus(i)],
      'The first loss of a half pays ${dollars(lossBonus(1))}, each one more '
      'in a row ${dollars(_step)} more, up to ${dollars(lossBonus(4))}.',
    );
  }

  Question _win() {
    final (how, rule) = _one(const [
      ('the bomb exploding', 'team_terrorist_win_bomb'),
      ('defusing the bomb', 'team_win_by_defusing_bomb'),
      ('killing everyone', 'team_elimination_bomb_map'),
      ('the time running out', 'team_win_by_time_running_out_bomb'),
    ]);
    return _money(
      'Your team wins by $how: what does each of you get?',
      _rule(rule),
      const [2700, 3000, 3250, 3500],
      'The bomb exploding or defused pays '
          '${dollars(_rule('team_terrorist_win_bomb'))}, any other win '
          '${dollars(_rule('team_elimination_bomb_map'))}.',
    );
  }

  Question _defused() {
    final k = 1 + rng.nextInt(4);
    final plant = _rule('team_planted_bomb_but_defused');
    return _money(
      '${k == 1 ? 'The first round' : 'Round $k'} of the half, all lost: you '
          'planted and they defused, so what does each of you get for it?',
      lossBonus(k) + plant,
      [lossBonus(k), for (var i = 1; i < 5; i++) lossBonus(i) + plant],
      'The loss pays ${dollars(lossBonus(k))}, and a plant that was defused '
          '${dollars(plant)} more.',
    );
  }

  Question _award() {
    final g = _one(_guns);
    final right = int0(g['award']);
    return _money('What does a kill with the ${g['name']} pay?', right, const [
      100,
      300,
      600,
      900,
    ], 'The ${g['name']} pays ${dollars(right)} a kill.');
  }

  Question _price() {
    final g = _one(_guns);
    final right = int0(g['price']);
    final near = {for (final o in _guns) int0(o['price'])}.toList()
      ..sort((a, b) => (a - right).abs().compareTo((b - right).abs()));
    return _money(
      'What does the ${g['name']} cost?',
      right,
      near.take(5),
      'The ${g['name']} costs ${dollars(right)}.',
    );
  }

  /// A full buy: its words and its price.
  (String, int) _set() {
    final g = _one([..._guns.where((g) => _full.contains(g['id']))]);
    final smoke = rng.nextBool();
    return (
      '${g['name']}, vest and helmet${smoke ? ' and a smoke' : ''}',
      int0(g['price']) +
          int0(_items['helmet']) +
          (smoke ? int0(_items['smokegrenade']) : 0),
    );
  }

  Question _buy() {
    final (what, cost) = _set();
    return _money('$what: what does it cost together?', cost, [
      for (final d in const [-500, -350, -200, 200, 350, 500]) cost + d,
    ], 'Together it is ${dollars(cost)}.');
  }

  Question _saving() {
    final (what, cost) = _set();
    final k = 1 + rng.nextInt(4);
    final bonus = lossBonus(k);
    final spend = 100 * (1 + rng.nextInt(20));
    final have = math.max(0, cost - bonus) + spend;
    final right = have + bonus - cost;
    return _money(
      'You have ${dollars(have)} in round $k of the half, all lost, and will '
          'lose this one too: how much can you spend now and still buy $what '
          'next round?',
      right,
      [
        for (final d in const [-900, -600, -300, 300, 600, 900]) right + d,
      ],
      '${dollars(have)} + ${dollars(bonus)} for the loss - ${dollars(cost)} '
          'for the buy = ${dollars(right)}.',
    );
  }
}
