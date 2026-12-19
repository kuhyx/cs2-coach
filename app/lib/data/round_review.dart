/// A match round he reviewed (the coach's "match_reviews", coach/gui_data.py
/// "review"): the week's review hours are their minutes.
library;

import 'package:cs2_coach/data/json.dart';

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
  });

  /// Reads one review.
  factory fromJson(Map<String, dynamic> j) => RoundReview(
    match: str(j['match']),
    tick: int0(j['tick']),
    round: int0(j['round']),
    date: str(j['date']),
    seconds: int0(j['seconds']),
    note: str(j['note']),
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
