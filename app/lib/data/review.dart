/// Claude's review of one drill session (coach/sessionreview.py).
library;

import 'package:cs2_coach/data/json.dart';
import 'package:cs2_coach/data/moment.dart';

/// A drill change Claude suggests, with kuhy's pick.
class DrillChange {
  /// A change; see the fields.
  const new({
    required this.id,
    required this.drill,
    required this.title,
    required this.why,
    required this.change,
    this.choice,
    this.note = '',
  });

  /// Reads one change.
  factory fromJson(Map<String, dynamic> j) => DrillChange(
    id: str(j['id']),
    drill: str(j['drill']),
    title: str(j['title']),
    why: str(j['why']),
    change: str(j['change']),
    choice: j['choice'] as String?,
    note: str(j['note']),
  );

  /// Its id (what /api/suggestion refers to).
  final String id;

  /// The drill it changes.
  final String drill;

  /// A short title.
  final String title;

  /// Why.
  final String why;

  /// What to change.
  final String change;

  /// implement, change or skip; null while open.
  final String? choice;

  /// kuhy's own changes.
  final String note;
}

/// One reviewed session.
class Review {
  /// A review; see the fields.
  const new({
    required this.id,
    required this.drill,
    required this.date,
    required this.status,
    this.hasVideo = false,
    this.videoSeconds,
    this.summary = '',
    this.right = const [],
    this.wrong = const [],
    this.improve = const [],
    this.next = const [],
    this.changes = const [],
    this.moments = const [],
  });

  /// Reads one review.
  factory fromJson(Map<String, dynamic> j) {
    final r = obj(j['review']);
    return Review(
      id: str(j['id']),
      drill: str(j['drill']),
      date: str(j['date']),
      status: str(j['status']),
      hasVideo: j['video'] is String,
      videoSeconds: numOrNull(j['video_s']),
      summary: str(r['summary']),
      right: strs(r['right']),
      wrong: strs(r['wrong']),
      improve: strs(r['improve']),
      next: [
        for (final d in objs(r['drills']))
          [str(d['drill']), str(d['why'])].join(': '),
      ],
      changes: [
        for (final c in objs(r['drill_changes'])) DrillChange.fromJson(c),
      ],
      moments: [for (final m in objs(r['moments'])) Moment.fromJson(m)]
        ..sort((a, b) => a.seconds.compareTo(b.seconds)),
    );
  }

  /// The session's id (also the video's).
  final String id;

  /// The drill.
  final String drill;

  /// The day.
  final String date;

  /// pending, done or failed.
  final String status;

  /// Whether the session was recorded.
  final bool hasVideo;

  /// The video's length, when known.
  final double? videoSeconds;

  /// Claude's summary.
  final String summary;

  /// What went right.
  final List<String> right;

  /// What went wrong.
  final List<String> wrong;

  /// What to improve.
  final List<String> improve;

  /// Drills to do next, with why.
  final List<String> next;

  /// Suggested drill changes.
  final List<DrillChange> changes;

  /// Marked moments in the video, in time order.
  final List<Moment> moments;

  /// Drill changes still waiting for kuhy's pick.
  int get open => changes.where((c) => c.choice == null).length;
}
