import 'dart:math' as math;

import 'package:cs2_coach/phone/damage.dart';
import 'package:cs2_coach/phone/economy.dart';
import 'package:cs2_coach/phone/question.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/phone_fixtures.dart';

/// Many questions of [ask], each checked for a sound set of answers.
List<Question> _many(Question Function() ask) {
  final all = [for (var i = 0; i < 600; i++) ask()];
  for (final q in all) {
    expect(q.choices.toSet(), hasLength(q.choices.length), reason: q.text);
    expect(q.choices.length, inInclusiveRange(2, 4), reason: q.text);
    expect(q.right, inInclusiveRange(0, q.choices.length - 1));
    expect(q.why, endsWith('.'));
  }
  return all;
}

String _answer(List<Question> all, String text) {
  final q = all.firstWhere((q) => q.text.contains(text));
  return q.choices[q.right];
}

void main() {
  test('economy: the money rules of the game', () {
    final eco = Economy(gameFactsJson(), math.Random(1));
    expect(
      [for (var k = 1; k < 6; k++) eco.lossBonus(k)],
      [1900, 2400, 2900, 3400, 3400],
    );
    final all = _many(eco.ask);
    expect(_answer(all, 'lose the first round'), r'$1900');
    expect(_answer(all, 'lose the first 3 rounds'), r'$2900');
    expect(_answer(all, 'wins by defusing'), r'$3500');
    expect(_answer(all, 'wins by killing'), r'$3250');
    expect(_answer(all, 'Round 2 of the half'), r'$3000');
    expect(_answer(all, 'kill with the AWP'), r'$100');
    expect(_answer(all, 'the AK-47 cost'), r'$2700');
    expect(_answer(all, 'AK-47, vest and helmet: what'), r'$3700');
    // spending the right sum leaves exactly the buy after the loss
    final q = all.firstWhere((q) => q.text.contains('spend now'));
    final [have, bonus, cost, right] = [
      for (final m in RegExp(r'\$(\d+)').allMatches(q.why))
        int.parse(m.group(1)!),
    ];
    expect(have + bonus - cost, right);
    expect(q.choices[q.right], '\$$right');
  });

  test('damage: the falloff, the head and the armor', () {
    final guns = {for (final g in gameFactsJson()['guns'] as List) g['id']: g};
    final ak = guns['ak47'] as Map<String, dynamic>;
    expect(damageOf(ak, 0, armor: false), 36);
    expect(damageOf(ak, 0), closeTo(27.9, 0.01));
    expect(damageOf(ak, 0, head: true), closeTo(111.6, 0.01));
    // 500 units, one step of the falloff
    expect(damageOf(ak, 500 / unitsPerM, armor: false), closeTo(35.28, 0.01));
    final all = _many(Damage(gameFactsJson(), math.Random(2)).ask);
    for (final kind in [
      'how much damage',
      'is he dead',
      'how many hits',
      'Which does more',
      'how far does one',
      'has the',
    ]) {
      expect(all.where((q) => q.text.contains(kind)), isNotEmpty, reason: kind);
    }
    expect(_answer(all, 'AWP, chest with a vest, 10 m: how many'), '1');
  });

  test('a missed question comes back after four others, none twice', () {
    var n = 0;
    final deck = Deck(() => Question('q${n++ ~/ 2}', const ['a'], 0, ''));
    final first = deck.next();
    deck.missed(first);
    final asked = [for (var i = 0; i < 5; i++) deck.next().text];
    expect(asked.indexOf(first.text), 3);
    expect({for (var i = 1; i < 5; i++) asked[i] != asked[i - 1]}, {true});
  });
}
