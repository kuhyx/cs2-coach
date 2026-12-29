/// The phone drills' side of the store: today's minutes, the lineups' boxes,
/// the game's numbers, and each answer on its way to the coach.
library;

import 'dart:convert';
import 'dart:math' as math;

import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/data/json.dart';
import 'package:cs2_coach/offline/disk.dart';
import 'package:cs2_coach/offline/outbox.dart';
import 'package:cs2_coach/phone/drills.dart';
import 'package:cs2_coach/services/callout_store.dart';
import 'package:cs2_coach/services/store.dart';

/// The most one answer pays, in seconds (coach/phoneminutes.py CAP_S).
const capS = 20.0;

/// This many wrong in a row stop the clock (coach/phoneminutes.py GUESSES).
const guesses = 3;

Map<String, dynamic> _read(OfflineDisk? disk, String name) =>
    switch (disk?.readText(name)) {
      null => <String, dynamic>{},
      final text => CoachApi.decodeObject(text),
    };

/// Today's seconds per phone drill, by the coach's rule, so the minutes show
/// with the PC off too.
class PhoneDay {
  /// The count kept in [disk], in memory only without one.
  new(this.disk) : _d = _read(disk, _file);

  static const _file = 'phone_today.json';

  /// Where it is kept.
  final OfflineDisk? disk;
  Map<String, dynamic> _d;

  static String _day(double at) =>
      DateTime.fromMillisecondsSinceEpoch((at * 1000).round())
          .toIso8601String()
          .substring(0, 10);

  /// Counts an answer in [drill] at [at] (epoch seconds), [s] seconds after
  /// the one before.
  void add(String drill, double at, double s, {required bool right}) {
    final day = _day(at);
    final secs = {if (_d['day'] == day) ...obj(_d['secs'])};
    final wrong = right ? 0 : int0(_d['wrong']) + 1;
    final last = num0(_d['last']);
    final pays = wrong < guesses
        ? math.max(0, math.min(math.min(s, capS), at - last))
        : 0;
    secs[drill] = num0(secs[drill]) + pays;
    _d = {'day': day, 'wrong': wrong, 'last': math.max(last, at), 'secs': secs};
    disk?.writeText(_file, jsonEncode(_d));
  }

  /// Whether the clock stands: [guesses] or more wrong in a row.
  bool get stopped => int0(_d['wrong']) >= guesses;

  /// The whole minutes of [drill] on the day of [at].
  int minutes(String drill, double at) =>
      _d['day'] == _day(at) ? num0(obj(_d['secs'])[drill]) ~/ 60 : 0;
}

/// The lineups' boxes: a right answer moves one up and asks it later, a wrong
/// one back to the start, as the place names do (coach/calloutquiz.py).
class PhoneCards {
  /// The boxes kept in [disk], in memory only without one.
  new(this.disk) : _d = _read(disk, _file);

  static const _file = 'phone_cards.json';
  static const _away = [600, 86400, 259200, 604800, 1814400];
  static const _miss = 300;

  /// Where they are kept.
  final OfflineDisk? disk;
  final Map<String, dynamic> _d;

  /// The box of [id]: 0 is new or missed.
  int box(String id) => int0(obj(_d[id])['box']);

  /// When [id] is asked again (epoch seconds), null when it is new.
  double? due(String id) => numOrNull(obj(_d[id])['due']);

  /// Scores an answer about [id] at [at].
  void score(String id, double at, {required bool right}) {
    final b = box(id);
    _d[id] = right
        ? {'box': b + 1, 'due': at + _away[math.min(b, _away.length - 1)]}
        : {'box': 0, 'due': at + _miss};
    disk?.writeText(_file, jsonEncode(_d));
  }
}

/// The phone drills on a [CoachStore].
extension PhoneStore on CoachStore {
  /// The guns, prices and money rules (/api/gamefacts), kept on the phone.
  Future<Map<String, dynamic>> gameFacts() async =>
      CoachApi.decodeObject(await text('gamefacts.json', '/api/gamefacts'));

  /// Each map's lineups (/api/lineups), kept on the phone.
  Future<Map<String, dynamic>> lineups() async => obj(
    CoachApi.decodeObject(await text('lineups.json', '/api/lineups'))['maps'],
  );

  /// Keeps both on the phone; [step] runs each request.
  Future<void> keepPhone(
    Future<void> Function(Future<void> Function()) step,
  ) async {
    await step(gameFacts);
    await step(lineups);
  }

  /// Records an answer in [drill], [s] seconds after the one before, for the
  /// plan day [day] when it is played ahead. It waits on the phone while the
  /// coach is out of reach.
  Future<void> answerPhone(
    PhoneDrill drill,
    double s, {
    required bool right,
    String? day,
  }) {
    final at = DateTime.now().millisecondsSinceEpoch / 1000;
    phoneDay.add(drill.id, at, s, right: right);
    return send('phone', {
      'drill': drill.id,
      'right': right,
      'at': at,
      's': s,
      'uid': newUid(),
      'for': ?day,
    });
  }
}
