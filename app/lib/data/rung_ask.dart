/// The spray rung asked however a verified session ended (the coach's
/// coach/rmask.py, idea 1797797687-1): review 1797797687 was verified, 33 of
/// 32 minutes, but ended "dropped" with no rung saved.
library;

import 'package:cs2_coach/data/json.dart';

/// One choice: [value] is the gun's rungs cleared, [label] the highest one.
typedef RungChoice = ({int value, String label});

/// The question the coach keeps until he answers it.
class RungAsk {
  /// A question; see the fields.
  const new({
    required this.drill,
    required this.question,
    required this.gun,
    required this.why,
    required this.date,
    required this.minutes,
    required this.choices,
    required this.initial,
  });

  /// The state's "rung_ask", null when nothing is asked.
  static RungAsk? parse(Object? v) {
    if (v is! Map<String, dynamic>) return null;
    final choices = [
      for (final c in objs(v['choices']))
        (value: int0(c['value']), label: str(c['label'])),
    ];
    if (choices.isEmpty) return null;
    final initial = int0(v['initial'], choices.first.value);
    return RungAsk(
      drill: str(v['drill']),
      question: str(v['question']),
      gun: str(v['gun']),
      why: str(v['why']),
      date: str(v['date']),
      minutes: num0(v['minutes']),
      choices: choices,
      initial: choices.any((c) => c.value == initial)
          ? initial
          : choices.first.value,
    );
  }

  /// The drill asked about.
  final String drill;

  /// "Highest rung cleared?".
  final String question;

  /// The ladder's gun, e.g. "AK-47".
  final String gun;

  /// How the session ended: "dropped" or "stale".
  final String why;

  /// Its day (YYYY-MM-DD).
  final String date;

  /// Its minutes on the ladder.
  final double minutes;

  /// "none" first, then each rung of [gun] from its pointer on.
  final List<RungChoice> choices;

  /// The measured one (a [choices] value).
  final int initial;
}
