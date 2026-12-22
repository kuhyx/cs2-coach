/// A rating entered by kuhy and a metric's target (split from state.dart).
library;

import 'package:cs2_coach/data/json.dart';

/// The highest Premier rating that is accepted (coach/gui_data.py has it too).
const maxRating = 40000;

/// A rating entered by kuhy.
class Rating {
  /// [rating] on [date].
  const new(this.date, this.rating, this.index);

  /// Reads one rating.
  factory fromJson(Map<String, dynamic> j) =>
      Rating(str(j['date']), num0(j['rating']), int0(j['_i'], -1));

  /// The day.
  final String date;

  /// The Premier rating.
  final double rating;

  /// Its index (for delete).
  final int index;
}

/// A metric's target (report.py).
class Target {
  /// A target of [target], [higher] better, called [label].
  const new(this.target, this.higher, this.label);

  /// Reads one target.
  factory fromJson(Map<String, dynamic> j) =>
      Target(num0(j['target']), j['higher'] != false, str(j['label']));

  /// The number.
  final double target;

  /// Whether higher is better.
  final bool higher;

  /// What it means.
  final String label;

  /// Relative distance to the target; above 0 is short of it.
  double gap(double value) => target == 0
      ? 0
      : higher
      ? (target - value) / target
      : (value - target) / target;
}
