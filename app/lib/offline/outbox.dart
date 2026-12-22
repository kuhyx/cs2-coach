/// What kuhy did on the phone while the coach was out of reach, kept until it
/// can be sent (kuhy, 2026-12-21: "if I do thing like review on phone while it
/// is offline, and then come online the granted time on phone should transfer
/// to pc").
///
/// A queued action keeps its own body: a review its day and its seconds as
/// they were when he finished it, so the PC credits the minutes to that day.
library;

import 'dart:convert';
import 'dart:math';

import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/offline/disk.dart';

/// The actions that wait for the coach when it cannot be reached. The drills
/// (start, finish, ...) need the PC at that moment, so they never wait.
const queued = {'review', 'suggestion', 'change_rating', 'rating', 'callout'};

/// The actions the coach counts once per `uid` (a review's minutes are paid
/// once, however many times the phone sends it).
const _counted = {'review', 'rating', 'callout'};

/// Whether [e] means the coach never got the request (offline, restarting).
bool undelivered(CoachApiException e) => const {0, 502, 503}.contains(e.status);

/// An action that was kept on the phone: the coach could not be reached, so it
/// goes out when the coach is back.
class QueuedAction extends CoachApiException {
  /// The note that the action waits.
  const new() : super(0, 'Saved on this phone, it goes to the coach later');
}

/// A new id for an action that must not be counted twice.
String newUid([Random? random]) {
  final r = random ?? Random.secure();
  return '${DateTime.now().microsecondsSinceEpoch.toRadixString(36)}'
      '-${r.nextInt(1 << 32).toRadixString(36)}';
}

/// The persisted queue.
class Outbox {
  /// The queue kept in [disk]'s `outbox.json`.
  new(this.disk) {
    final text = disk.readText(_name);
    if (text == null) return;
    for (final e in jsonDecode(text) as List<dynamic>) {
      final item = e as Map<String, dynamic>;
      _items.add((
        item['action'] as String,
        item['body'] as Map<String, dynamic>,
      ));
    }
  }

  static const _name = 'outbox.json';

  /// Where it is kept.
  final OfflineDisk disk;
  final _items = <(String, Map<String, dynamic>)>[];

  /// How many actions wait.
  int get length => _items.length;

  /// Whether an [action] waits.
  bool waits(String action) => _items.any((i) => i.$1 == action);

  /// [body] with the `uid` the coach counts it by, for the actions it counts.
  Map<String, Object?> stamped(String action, Map<String, Object?> body) =>
      _counted.contains(action) && body['uid'] == null
      ? {...body, 'uid': newUid()}
      : body;

  /// Queues [action] and keeps the queue.
  void add(String action, Map<String, Object?> body) {
    _items.add((action, {...body}));
    _save();
  }

  /// Sends what waits, oldest first, to [api]; how many went. It stops at the
  /// first one the coach cannot be reached for; one the coach answers with an
  /// error is dropped (it would fail the same way every time and hold up
  /// the ones behind it).
  Future<int> flush(CoachApi api) async {
    var sent = 0;
    while (_items.isNotEmpty) {
      final (action, body) = _items.first;
      try {
        await api.post(action, body);
        sent++;
      } on CoachApiException catch (e) {
        if (undelivered(e)) break;
      }
      _items.removeAt(0);
      _save();
    }
    return sent;
  }

  void _save() => disk.writeText(
    _name,
    jsonEncode([
      for (final (a, b) in _items) {'action': a, 'body': b},
    ]),
  );
}
