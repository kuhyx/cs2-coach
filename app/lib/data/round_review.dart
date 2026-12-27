/// A match round he reviewed (the coach's "match_reviews", coach/gui_data.py
/// "review"): the week's review hours are their minutes.
library;

import 'package:cs2_coach/data/json.dart';
import 'package:phone_claude/phone_claude.dart';

/// One reviewed round.
class RoundReview {
  /// A review; see the fields.
  const new({
    required this.match,
    required this.tick,
    required this.round,
    required this.date,
    required this.seconds,
    required this.note,
    this.feedback,
  });

  /// Reads one review.
  factory fromJson(Map<String, dynamic> j) => RoundReview(
    match: str(j['match']),
    tick: int0(j['tick']),
    round: int0(j['round']),
    date: str(j['date']),
    seconds: int0(j['seconds']),
    note: str(j['note']),
    feedback: RoundFeedback.fromJson(j['feedback']),
  );

  /// The match's id (its demo's name).
  final String match;

  /// The flagged moment's tick (its `demo_gototick`).
  final int tick;

  /// Its round number (1-based), 0 in a review saved without one.
  final int round;

  /// The day he reviewed it (YYYY-MM-DD).
  final String date;

  /// The seconds he was active on its review page (review_clock.dart).
  final int seconds;

  /// What he will do instead.
  final String note;

  /// Claude's read of it (coach/roundreview.py), null in a review saved
  /// before Claude read them.
  final RoundFeedback? feedback;
}

/// Claude's read of one round review: is his read and his plan a good
/// idea, what to correct (kuhy, 2026-12-19: "are my thoughts and answers
/// going anywhere? Is Claude reading them").
class RoundFeedback {
  /// A read; see the fields.
  const new({
    required this.status,
    this.feedback = '',
    this.read = '',
    this.plan = '',
    this.corrections = const [],
    this.lessons = const [],
    this.drills = const [],
    this.by,
    this.why = '',
  });

  /// Reads a review's "feedback", null when it has none.
  static RoundFeedback? fromJson(Object? v) {
    if (v is! Map<String, dynamic>) return null;
    return RoundFeedback(
      status: str(v['status']),
      feedback: str(v['feedback']),
      read: str(v['read']),
      plan: str(v['plan']),
      corrections: strs(v['corrections']),
      lessons: strs(v['lessons']),
      by: AnsweredBy.values.asNameMap()[str(v['by'])],
      why: str(v['why']),
      drills: [
        for (final c in objs(v['drill_changes']))
          if (str(c['title']).isNotEmpty) str(c['title']),
      ],
    );
  }

  /// pending (Claude is reading it), done or failed.
  final String status;

  /// Its summary.
  final String feedback;

  /// Whether his read of the round is right, and why.
  final String read;

  /// Whether his plan is a good idea, and why.
  final String plan;

  /// Where he misjudged it.
  final List<String> corrections;

  /// Rules for his next games.
  final List<String> lessons;

  /// The titles of the drill changes it asked for.
  final List<String> drills;

  /// Who on the phone read it or is reading it, null: the PC.
  final AnsweredBy? by;

  /// Why the phone could not read it, in plain words; else empty.
  final String why;

  /// Claude is still reading it.
  bool get pending => status == 'pending';

  /// Claude read it.
  bool get done => status == 'done';
}

/// His latest review of the flagged round of match [match] at [tick] (round
/// [round]), null when he has none. The tick is what the review was saved
/// against; the coach re-analyses a match and may move a flag's tick, so the
/// same round number of the same match counts too: he dies once a round, so
/// every flag of a round is that death.
RoundReview? reviewOf(
  Iterable<RoundReview> all,
  String match,
  int tick,
  int round,
) {
  RoundReview? last;
  for (final r in all) {
    if (r.match == match &&
        (r.tick == tick || (r.round > 0 && r.round == round))) {
      last = r;
    }
  }
  return last;
}
