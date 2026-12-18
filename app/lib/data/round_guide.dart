/// A flagged round's guided review (coach/roundguide.py): where to stop the
/// demo, what happened there in numbers, and questions whose answer the demo
/// holds (kuhy, 2026-12-18: "I dont really know what to do while watching").
library;

import 'package:cs2_coach/data/json.dart';

/// One question of the guide.
class GuideQuestion {
  /// A question; see the fields.
  const new({
    required this.q,
    required this.options,
    this.answer,
    this.why = '',
  });

  /// Reads one question.
  factory fromJson(Map<String, dynamic> j) {
    final options = strs(j['options']);
    final a = j['answer'];
    return GuideQuestion(
      q: str(j['q']),
      options: options,
      answer: a is int && a >= 0 && a < options.length ? a : null,
      why: str(j['why']),
    );
  }

  /// The question.
  final String q;

  /// Its choices.
  final List<String> options;

  /// The right choice's index, from the demo; null: his own judgement.
  final int? answer;

  /// The number behind the answer, such as `0.25 s apart`.
  final String why;
}

/// The guide of one flagged round.
class RoundGuide {
  /// A guide; see the fields.
  const new({
    required this.jumps,
    required this.questions,
    this.myGun = '',
    this.hisGun = '',
    this.myHp,
    this.nades = const [],
  });

  /// Reads a flagged round's "guide", null when it has none.
  static RoundGuide? fromJson(Object? v) {
    if (v is! Map<String, dynamic>) return null;
    final f = obj(v['facts']);
    return RoundGuide(
      jumps: [
        for (final j in objs(v['jumps'])) (str(j['label']), str(j['cmd'])),
      ],
      questions: [for (final q in objs(v['questions'])) .fromJson(q)],
      myGun: str(f['my_gun']),
      hisGun: str(f['his_gun']),
      myHp: f['my_hp'] is int ? f['my_hp'] as int : null,
      nades: strs(f['nades']),
    );
  }

  /// Where to stop the demo: (what to look at, the console command).
  final List<(String, String)> jumps;

  /// The questions, in order.
  final List<GuideQuestion> questions;

  /// His gun, '' when unknown.
  final String myGun;

  /// The killer's gun, '' when unknown.
  final String hisGun;

  /// His health as the duel began, null when unknown.
  final int? myHp;

  /// The grenades he threw that round before he died.
  final List<String> nades;
}
