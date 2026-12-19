/// A flagged round's guided review (coach/roundguide.py): where to stop the
/// replay, what happened there in numbers, and questions whose answer the
/// demo holds (kuhy, 2026-12-18: "I dont really know what to do while
/// watching").
library;

import 'package:cs2_coach/data/json.dart';

/// One stop of the guide.
class GuideJump {
  /// A stop [t] seconds from the moment; see the fields.
  const new({required this.t, this.label = '', this.cmd = ''});

  /// Reads stop [i]: without its "t", the set-up (the first) sits 5 s
  /// before the moment and the others 3 s.
  factory fromJson(Map<String, dynamic> j, int i) => GuideJump(
    label: str(j['label']),
    cmd: str(j['cmd']),
    t: numOrNull(j['t']) ?? (i == 0 ? -5 : -3),
  );

  /// What to look at there.
  final String label;

  /// The CS2 console command that stops the demo there.
  final String cmd;

  /// Seconds from the moment (his death), negative before it.
  final double t;

  /// Played at quarter speed (his first shot: was he still?).
  bool get quarter =>
      cmd.contains('demo_timescale 0.25') ||
      label.toLowerCase().contains('quarter speed');

  /// The label's head, such as `The set-up, 5 s before`.
  String get name => label.split(':').first.trim();
}

/// One question of the guide.
class GuideQuestion {
  /// A question; see the fields.
  const new({
    required this.q,
    required this.options,
    this.answer,
    this.why = '',
    this.hint = '',
    this.jump,
    this.t,
  });

  /// Reads one question.
  factory fromJson(Map<String, dynamic> j) {
    final options = strs(j['options']);
    final a = j['answer'];
    final jump = j['jump'];
    return GuideQuestion(
      q: str(j['q']),
      options: options,
      answer: a is int && a >= 0 && a < options.length ? a : null,
      why: str(j['why']),
      hint: str(j['hint']),
      jump: jump is int ? jump : null,
      t: numOrNull(j['t']),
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

  /// What to look at when he is not sure, such as `nearest teammate 1900 u
  /// away`; '' when the coach has none.
  final String hint;

  /// The guide's stop that shows the answer, null when none does.
  final int? jump;

  /// Seconds from the moment that show the answer, null when unknown.
  final double? t;
}

/// The one question a kind he already reads right asks first
/// (coach/roundrepeat.py): "Same as round X?". Yes saves [note] and skips
/// the rest; No opens the whole guide.
class GuideConfirm {
  /// A confirm; see the fields.
  const new({
    required this.q,
    required this.note,
    this.earlier = '',
    this.read = '',
  });

  /// Reads a guide's "confirm", null when it has none.
  static GuideConfirm? fromJson(Object? v) {
    if (v is! Map<String, dynamic>) return null;
    final q = str(v['q']);
    final note = str(v['note']);
    if (q.isEmpty || note.isEmpty) return null;
    return GuideConfirm(
      q: q,
      note: note,
      earlier: str(v['earlier']),
      read: str(v['read']),
    );
  }

  /// The question, such as `Same as round 14?`.
  final String q;

  /// The note a Yes saves: the question's round and his note then.
  final String note;

  /// What he wrote about that round.
  final String earlier;

  /// Claude's read of that review.
  final String read;

  /// His answer as the coach saves it with the review.
  Map<String, Object?> answer({required bool same}) => {
    'q': q,
    'pick': same ? 'Yes' : 'No',
    'demo': null,
  };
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
    this.confirm,
  });

  /// Reads a flagged round's "guide", null when it has none.
  static RoundGuide? fromJson(Object? v) {
    if (v is! Map<String, dynamic>) return null;
    final f = obj(v['facts']);
    return RoundGuide(
      jumps: [for (final (i, j) in objs(v['jumps']).indexed) .fromJson(j, i)],
      questions: [for (final q in objs(v['questions'])) .fromJson(q)],
      myGun: str(f['my_gun']),
      hisGun: str(f['his_gun']),
      myHp: f['my_hp'] is int ? f['my_hp'] as int : null,
      nades: strs(f['nades']),
      confirm: .fromJson(v['confirm']),
    );
  }

  /// Where to stop the replay, in order.
  final List<GuideJump> jumps;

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

  /// The quick question asked before the rest, null: the whole guide.
  final GuideConfirm? confirm;

  /// Where question [q]'s answer shows: its stop, or a bare time; null when
  /// it names neither.
  GuideJump? stopOf(GuideQuestion q) {
    if (q.jump case final i? when i >= 0 && i < jumps.length) return jumps[i];
    if (q.t case final t?) return GuideJump(t: t);
    return null;
  }
}

/// His answers to a guide's questions: the option he picked per question,
/// and the ones he was not sure of. They go to the coach with his note,
/// so Claude reads them (coach/roundreview.py).
class GuideAnswers {
  /// The option index he picked, by question index.
  final picked = <int, int>{};

  /// The questions he tapped "Not sure" on.
  final unsure = <int>{};

  /// What the coach saves: per question of [g], his pick ('Not sure', null:
  /// none) next to the demo's answer (null: his own judgement).
  List<Map<String, Object?>> toJson(RoundGuide g) => [
    for (final (i, q) in g.questions.indexed)
      {
        'q': q.q,
        'pick': switch (picked[i]) {
          final k? => q.options[k],
          _ => unsure.contains(i) ? 'Not sure' : null,
        },
        'demo': q.answer == null ? null : q.options[q.answer!],
      },
  ];
}
