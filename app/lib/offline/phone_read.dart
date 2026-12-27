/// A waiting round review read on the phone while the coach is out of reach:
/// by Claude there, else by its small model. The reading goes to the coach
/// with the review, which then does not read it again (coach/phonereview.py).
/// Drill ideas, demos and video stay on the PC.
library;

import 'dart:convert';

import 'package:cs2_coach/data/json.dart';
import 'package:cs2_coach/data/round_brief.dart';
import 'package:cs2_coach/data/round_prompt.g.dart';
import 'package:cs2_coach/data/round_review.dart';
import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/offline/outbox.dart';
import 'package:phone_claude/phone_claude.dart';

const _texts = ['feedback', 'read', 'plan'];
const _lists = ['corrections', 'lessons'];

/// The phone's readings of the reviews waiting in [box].
class PhoneReads {
  /// Over the queue [box].
  new(this.box);

  /// The queue.
  final Outbox box;

  /// Each review being read or failed, by uid, as a review's "feedback".
  final _shown = <Object?, Map<String, dynamic>>{};

  /// The waiting reviews an earlier run of the app asked the phone about and
  /// never heard of: claude-phone may still run them.
  List<Map<String, dynamic>> unheard() => [
    for (final body in box.bodies('review'))
      if (Outbox.askedId(body) != null &&
          body['read_by'] == null &&
          !box.holds(body['uid']) &&
          !_shown.containsKey(body['uid']))
        body,
  ];

  /// [kept] (the coach's reviews), then the waiting ones the phone touched.
  List<RoundReview> overlay(List<RoundReview> kept) => [
    ...kept,
    for (final body in box.bodies('review'))
      if (_feedbackOf(body) case final feedback?)
        RoundReview.fromJson({...body, 'feedback': feedback}),
  ];

  Map<String, dynamic>? _feedbackOf(Map<String, dynamic> body) =>
      body['read_by'] == null
      ? _shown[body['uid']]
      : {...obj(body['feedback']), 'status': 'done', 'by': body['read_by']};

  /// Reads the waiting review [body], which is not sent meanwhile; [changed]
  /// when what shows changes. Whether the phone read it. Without claude-phone
  /// nothing shows.
  Future<bool> read(
    Map<String, Object?> body,
    CoachState? state,
    void Function() changed,
  ) async {
    final uid = body['uid']! as String;
    // no state yet: nothing to tell the phone about the round
    if (state == null) return false;
    box.hold(uid);
    try {
      await PhoneClaude.instance.status();
      final ask = _ask(body, state);
      _shown[uid] = {'status': 'pending', 'by': AnsweredBy.phoneClaude.name};
      changed();
      box.asked(uid, ask.id);
      final answer = await PhoneClaude.instance.ask(ask);
      box.read(uid, _reading(answer.data), answer.by.name);
      changed();
      return true;
    } on PhoneClaudeException catch (e) {
      if (e.code == PhoneClaudeException.notInstalled) {
        _shown.remove(uid);
      } else {
        _shown[uid] = {'status': 'failed', 'why': phoneFailure(e.code)};
        changed();
      }
      return false;
    } finally {
      box.release(uid);
    }
  }

  PhoneAsk _ask(Map<String, Object?> body, CoachState state) {
    final brief = roundBrief(body, {
      for (final m in state.matches) m.id: m.raw,
    }, overlay(state.roundReviews));
    final short = jsonEncode(localBrief(brief));
    // the kept id joins a question that still runs
    return PhoneAsk(
      id: Outbox.askedId(body),
      system: roundSystem,
      prompt: 'ROUND REVIEW:\n${jsonEncode(brief)}',
      effort: 'medium',
      schema: roundSchema,
      local: PhoneLocal(
        system: roundLocalSystem,
        prompt: short.length > roundLocalChars
            ? short.substring(0, roundLocalChars)
            : short,
      ),
    );
  }

  /// [data] as a whole reading, else a `model_error`.
  Map<String, Object?> _reading(Object? data) {
    if (data is Map<String, dynamic> &&
        _texts.every((k) => str(data[k]).trim().isNotEmpty) &&
        _lists.every((k) => data[k] is List<dynamic>)) {
      return {
        for (final k in _texts) k: data[k],
        for (final k in _lists) k: strs(data[k]),
      };
    }
    throw const PhoneClaudeException('model_error', 'not a whole reading');
  }
}

/// Why the phone gave no reading, in plain words.
String phoneFailure(String code) {
  final why = switch (code) {
    'limit' => 'Claude on the phone is at its usage limit',
    'not_set_up' => 'Claude on the phone is not set up (open claude-phone)',
    'not_logged_in' =>
      'Claude on the phone is not logged in (open claude-phone and log in)',
    'offline' => 'the phone is offline',
    'no_local_model' =>
      'the small model is not downloaded (open claude-phone on Wi-Fi)',
    'not_allowed' => 'claude-phone did not let this app ask (update both apps)',
    'busy_update' => 'claude-phone is updating',
    'model_error' => 'the answer was not usable',
    PhoneClaudeException.timeout => 'it took too long',
    _ => 'claude-phone stopped before it answered',
  };
  return 'Not read on the phone: $why. The PC reads it when it is back.';
}
