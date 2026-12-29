/// The questions of the phone's quizzes: four answers to pick from, and the
/// missed ones asked again a little later.
library;

import 'dart:math' as math;

/// One question.
class Question {
  /// [text] with [choices], of which number [right] is right; [why] explains
  /// it after a miss.
  const new(this.text, this.choices, this.right, this.why);

  /// A yes or no question.
  factory yesNo(String text, String why, {required bool yes}) =>
      Question(text, const ['Yes', 'No'], yes ? 0 : 1, why);

  /// A question whose answer is the number [right], beside up to three of
  /// [others], in order, each shown by [show].
  factory number(
    String text,
    int right,
    Iterable<int> others,
    String why,
    math.Random rng,
    String Function(int v) show,
  ) {
    final wrong = {...others}.where((v) => v != right && v >= 0).toList()
      ..shuffle(rng);
    final all = [right, ...wrong.take(3)]..sort();
    return Question(text, [...all.map(show)], all.indexOf(right), why);
  }

  /// What is asked, one sentence.
  final String text;

  /// The answers.
  final List<String> choices;

  /// The right one's index.
  final int right;

  /// Why it is right, one sentence.
  final String why;
}

/// Asks what [make] makes up, never the same twice in a row, and what he
/// missed again after [_back] others.
class Deck {
  /// A deck of [make]'s questions.
  new(this.make);

  static const _back = 4;

  /// Makes up a question.
  final Question Function() make;
  final _missed = <(int, Question)>[];
  int _asked = 0;
  String _last = '';

  /// The next question.
  Question next() {
    _asked++;
    var q = _missed.isNotEmpty && _missed.first.$1 <= _asked
        ? _missed.removeAt(0).$2
        : make();
    for (var i = 0; i < 9 && q.text == _last; i++) {
      q = make();
    }
    _last = q.text;
    return q;
  }

  /// Asks [q] again later.
  void missed(Question q) => _missed.add((_asked + _back, q));
}
