/// The callouts trainer's side of the store: each map's quiz is kept on the
/// phone, and an answer is scored on the kept copy and sent when the coach is
/// reachable, so the names are learned with the PC off too.
library;

import 'dart:convert';

import 'package:cs2_coach/data/callouts.dart';
import 'package:cs2_coach/data/coach_api.dart';
import 'package:cs2_coach/data/json.dart';
import 'package:cs2_coach/offline/outbox.dart';
import 'package:cs2_coach/services/store.dart';

/// The action that records one answer.
const _action = 'callout';
const _listFile = 'callouts.json';
String _quizFile(String map) => 'callouts/$map.json';
double _now() => DateTime.now().millisecondsSinceEpoch / 1000;

/// The callouts on a [CoachStore].
extension CalloutStore on CoachStore {
  bool get _waiting => outbox?.waits(_action) ?? false;

  /// The maps, the ones he plays most first. With the coach out of reach, or
  /// answers not sent yet, the counts are those of the kept quizzes.
  Future<List<CalloutMap>> loadCalloutMaps() async {
    final (json, fresh) = await _keptOr(_listFile, '/api/callouts');
    final maps = calloutMaps(json);
    if (fresh) return maps;
    return [for (final m in maps) _counted(m)];
  }

  CalloutMap _counted(CalloutMap m) {
    final kept = disk?.readText(_quizFile(m.map));
    return kept == null ? m : m.counted(CoachApi.decodeObject(kept), _now());
  }

  /// [map]'s quiz as the coach sends it, else the kept copy in its order now.
  Future<Map<String, dynamic>> loadCalloutQuiz(String map) async {
    final (json, fresh) = await _keptOr(_quizFile(map), '/api/callouts/$map');
    return fresh ? json : ordered(json, _now());
  }

  /// [path]'s JSON from the coach, kept as [name], and true; the kept copy
  /// and false while the coach is out of reach or answers wait for it (its
  /// own copy does not know them yet), or when it fails.
  Future<(Map<String, dynamic>, bool)> _keptOr(String name, String path) async {
    final kept = disk?.readText(name);
    if (kept != null && (error != null || _waiting)) {
      return (CoachApi.decodeObject(kept), false);
    }
    try {
      final json = await api.getJson(path);
      final text = jsonEncode(json);
      if (text != kept) disk?.writeText(name, text);
      return (json, true);
    } on CoachApiException {
      if (kept == null) rethrow;
      return (CoachApi.decodeObject(kept), false);
    }
  }

  /// Records an answer about [place] on [map]. With the coach out of reach it
  /// waits on the phone, and no error is thrown.
  Future<void> answerCallout(
    String map,
    String place, {
    required bool right,
  }) async {
    final at = _now();
    final kept = disk?.readText(_quizFile(map));
    if (kept != null) {
      final quiz = CoachApi.decodeObject(kept);
      disk!.writeText(
        _quizFile(map),
        jsonEncode(answered(quiz, place, right: right, at: at)),
      );
    }
    final body = <String, Object?>{
      'map': map,
      'place': place,
      'right': right,
      'at': at,
      'uid': newUid(),
    };
    await send(_action, body);
  }

  /// Posts one answer, [body] of [action]. With the coach out of reach it
  /// waits on the phone, and no error is thrown.
  Future<void> send(String action, Map<String, Object?> body) async {
    // behind the ones that wait, so they reach the coach in order
    if (outbox != null && (error != null || outbox!.waits(action))) {
      return queue(action, body);
    }
    try {
      await api.post(action, body);
    } on CoachApiException catch (e) {
      if (outbox == null || !undelivered(e)) rethrow;
      queue(action, body);
    }
  }

  /// Keeps every map's quiz on the phone, asking only for those whose rev
  /// changed; [step] runs each request. Nothing while answers wait.
  Future<void> keepCallouts(
    Future<void> Function(Future<void> Function()) step,
  ) async {
    if (_waiting) return;
    await step(() async {
      for (final m in await loadCalloutMaps()) {
        final kept = disk?.readText(_quizFile(m.map));
        if (kept != null && str(CoachApi.decodeObject(kept)['rev']) == m.rev) {
          continue;
        }
        await step(() => loadCalloutQuiz(m.map));
      }
    });
  }
}
