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
    required this.date,
    required this.seconds,
    required this.note,
  });

  /// Reads one review.
  factory fromJson(Map<String, dynamic> j) => RoundReview(
    match: str(j['match']),
    tick: int0(j['tick']),
    date: str(j['date']),
    seconds: int0(j['seconds']),
    note: str(j['note']),
  );

  /// The match's id (its demo's name).
  final String match;

  /// The flagged moment's tick (its `demo_gototick`).
  final int tick;

  /// The day he reviewed it (YYYY-MM-DD).
  final String date;

  /// How long its review sheet was open (the coach caps it at 15 min).
  final int seconds;

  /// What he will do instead.
  final String note;
}
