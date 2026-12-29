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
import 'package:phone_claude/phone_claude.dart';

/// The actions that wait for the coach when it cannot be reached. The drills
/// (start, finish, ...) need the PC at that moment, so they never wait.
const queued = {
  'review',
  'suggestion',
  'change_rating',
  'rating',
  'callout',
  _phone,
};

/// A phone drill's answer; those that wait go out many at a time, an hour
/// offline is 600 of them.
const _phone = 'phone';
const _batch = 200;

/// The actions the coach counts once per `uid` (a review's minutes are paid
/// once, however many times the phone sends it).
const _counted = {'review', 'rating', 'callout', _phone};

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
  static const _ask = 'phone_ask';

  /// Where it is kept.
  final OfflineDisk disk;
  final _items = <(String, Map<String, dynamic>)>[];

  /// The uids the phone is reading (phone_read.dart): not sent meanwhile. Kept
  /// in memory only, so after a restart the coach reads them itself.
  final _held = <Object?>{};

  /// The one on its way: nothing is added to it any more.
  (String, Map<String, dynamic>)? _sending;

  /// Keeps the action of [uid] back until [release].
  void hold(String uid) => _held.add(uid);

  /// Whether the action of [uid] is kept back.
  bool holds(Object? uid) => _held.contains(uid);

  /// The id the phone was asked under about [body], null if none.
  static String? askedId(Map<String, dynamic> body) => body[_ask] as String?;

  /// Lets the action of [uid] go.
  void release(String uid) => _held.remove(uid);

  /// The waiting bodies of [action], oldest first.
  Iterable<Map<String, dynamic>> bodies(String action) => [
    for (final (a, b) in _items)
      if (a == action) b,
  ];

  /// Keeps the phone's reading with the waiting review of [uid], so the coach
  /// stores it and does not read the review again.
  void read(String uid, Map<String, Object?> feedback, String by) {
    for (final (_, body) in _items) {
      if (body['uid'] != uid) continue;
      body['feedback'] = feedback;
      body['read_by'] = by;
    }
    _save();
  }

  /// Keeps the [id] the phone is asked under with the waiting review of [uid].
  void asked(String uid, String id) {
    for (final (_, body) in _items) {
      if (body['uid'] == uid) body[_ask] = id;
    }
    _save();
  }

  /// Stops the phone's question about [body], if one was asked and not read:
  /// it outlives the app, and would run beside the coach's reading.
  Future<void> _cancelAsk(Map<String, dynamic> body) async {
    final id = body.remove(_ask);
    if (id is! String || body['read_by'] != null) return;
    // never throws; unconfirmed, the review still goes to the coach
    await PhoneClaude.instance.cancel(id);
  }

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
    final last = _items.lastOrNull;
    if (action == _phone && last?.$1 == _phone && last != _sending) {
      final answers = last!.$2['answers'] as List<dynamic>;
      if (answers.length < _batch) {
        answers.add(body);
        return _save();
      }
    }
    _items.add((
      action,
      action == _phone
          ? {
              'answers': <dynamic>[body],
            }
          : {...body},
    ));
    _save();
  }

  /// Sends what waits, oldest first, to [api]; how many went. It stops at the
  /// first one the coach cannot be reached for; one the coach answers with an
  /// error is dropped (it would fail the same way every time and hold up
  /// the ones behind it).
  Future<int> flush(CoachApi api) async {
    var sent = 0;
    for (final item in List.of(_items)) {
      final (action, body) = item;
      // another flush sent it, or the phone is reading it
      if (!_items.contains(item) || _held.contains(body['uid'])) continue;
      await _cancelAsk(body);
      _sending = item;
      try {
        await api.post(action, body);
        sent++;
      } on CoachApiException catch (e) {
        if (undelivered(e)) break;
      } finally {
        _sending = null;
      }
      _items.remove(item);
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
