/// One go at a phone drill: the clock behind each answer, and the bar every
/// phone drill's screen has.
library;

import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/phone/drills.dart';
import 'package:cs2_coach/phone/phone_store.dart';
import 'package:cs2_coach/services/store.dart';
import 'package:design_system/design_system.dart';
import 'package:material_ui/material_ui.dart';

/// Now, in epoch seconds.
double epochNow() => DateTime.now().millisecondsSinceEpoch / 1000;

/// How long a right answer stays before the next question.
const rightFor = Duration(milliseconds: 1200);

/// One go at a phone drill: it times the answers and sends them.
class PhoneRun {
  /// A go at [drill], for the plan day [day] when played ahead.
  new(this.store, this.drill, {this.day});

  /// The coach.
  final CoachStore store;

  /// The drill.
  final PhoneDrill drill;

  /// The plan day it is played ahead for, null for today.
  final String? day;
  double _last = epochNow();

  /// Today's minutes, and that the clock stands after three misses in a row.
  String get minutes =>
      '${store.phoneDay.minutes(drill.id, epochNow())}′ today'
      '${store.phoneDay.stopped ? ', paused' : ''}';

  /// Its name and today's minutes, for the app bar.
  String get title => '${drill.title} · $minutes';

  /// Records an answer; [context] shows why when it could not be kept.
  Future<void> answer(BuildContext context, {required bool right}) async {
    final now = epochNow();
    final s = now - _last;
    _last = now;
    try {
      await store.answerPhone(drill, s, right: right, day: day);
    } on CoachApiException catch (e) {
      if (context.mounted) showError(context, 'Not saved: $e');
    }
  }
}

/// The bar of [run]'s screen: its name and minutes, shrunk to the width.
AppBar phoneBar(PhoneRun run, {List<Widget>? actions}) => AppBar(
  title: FittedBox(fit: BoxFit.scaleDown, child: Text(run.title)),
  actions: actions,
);
