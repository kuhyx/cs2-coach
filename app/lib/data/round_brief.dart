/// What a reader on the phone gets about one round review: the app's copy of
/// coach/roundreview.py `brief()`, tested on the same case
/// (tests/fixtures/round_brief.json).
library;

import 'package:cs2_coach/data/json.dart';
import 'package:cs2_coach/data/round_prompt.g.dart';
import 'package:cs2_coach/data/round_review.dart';
import 'package:phone_claude/phone_claude.dart';

/// The brief of the review body [r]; [reports]: the match reports by id;
/// [others]: his other round reviews, oldest first.
Map<String, Object?> roundBrief(
  Map<String, dynamic> r,
  Map<String, Map<String, dynamic>> reports,
  List<RoundReview> others,
) {
  final rep = reports[str(r['match'])];
  final f = _flagOf(rep, int0(r['tick']), int0(r['round']));
  final g = obj(f?['guide']);
  final mine = objs(r['answers']);
  return {
    'review': {
      for (final k in ['date', 'match', 'round', 'note', 'seconds']) k: r[k],
    },
    'answers': mine.isEmpty
        ? null
        : [
            for (final a in mine) {...a, 'verdict': _verdict(a)},
          ],
    'answers_note': mine.isEmpty
        ? 'his answers to the questions were not saved with this review'
        : null,
    'flag': f == null ? null : {for (final k in roundFlagKeys) k: f[k]},
    'guide': g.isEmpty
        ? null
        : {
            'facts': g['facts'],
            'questions': [for (final q in objs(g['questions'])) _question(q)],
          },
    'match': rep == null
        ? null
        : {
            for (final k in ['map', 'leak', 'verdict']) k: rep[k],
          },
    'earlier': [
      for (final o in others.skip(
        others.length > roundEarlier ? others.length - roundEarlier : 0,
      ))
        {
          'date': o.date,
          'round': o.round,
          'note': _cut(o.note, 400),
          'lessons': _coachRead(o)?.lessons ?? const <String>[],
          'kind': _flagOf(reports[o.match], o.tick, o.round)?['kind'],
          'read': _cut((_coachRead(o)?.read ?? '').trim(), 300),
        },
    ],
  };
}

/// [o]'s feedback where it may count as the coach's read: the phone's small
/// model's is unchecked (coach's `coach_read`).
RoundFeedback? _coachRead(RoundReview o) =>
    o.feedback?.by == AnsweredBy.phoneModel ? null : o.feedback;

/// The small model's shorter brief of [brief]: no earlier reviews.
Map<String, Object?> localBrief(Map<String, Object?> brief) {
  final flag = obj(brief['flag']);
  return {
    'note': obj(brief['review'])['note'],
    'answers': brief['answers'],
    'flag': {
      for (final k in ['why', 'kind', 'place']) k: flag[k],
    },
    'facts': obj(brief['guide'])['facts'],
    'map': obj(brief['match'])['map'],
  };
}

/// The flag a review is of: by tick, else by round (coach's `flag_of`).
Map<String, dynamic>? _flagOf(
  Map<String, dynamic>? report,
  int tick,
  int round,
) {
  final flags = objs(report?['flagged_rounds']);
  return flags.where((f) => f['tick'] == tick).firstOrNull ??
      flags.where((f) => round > 0 && f['round'] == round).firstOrNull;
}

Map<String, Object?> _question(Map<String, dynamic> q) {
  final answer = q['answer'];
  return {
    for (final k in ['q', 'options', 'why', 'hint']) k: q[k],
    'demo': answer is int ? (q['options'] as List<dynamic>)[answer] : null,
  };
}

String _verdict(Map<String, dynamic> a) {
  final pick = a['pick'];
  final demo = a['demo'];
  if (pick == null) return 'not answered';
  if (pick == 'Not sure') return 'not sure';
  if (demo == null) return 'his own judgement: no demo answer';
  return pick == demo ? 'right' : 'wrong';
}

String _cut(String s, int n) => s.length > n ? s.substring(0, n) : s;
