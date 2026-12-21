/// A flagged round's first-person clip as the coach's state has it: the file,
/// why it is not there yet, and how far its recording is (coach/clipstatus.py).
library;

import 'package:cs2_coach/data/json.dart';
import 'package:cs2_coach/data/state.dart';

/// Where the coach is in recording a round's view (data/clips/progress.json):
/// what it does now and how many of its steps are finished.
class ClipProgress {
  /// A recording at step [done] of [total], doing [label].
  const new(this.label, this.done, this.total);

  /// Reads the coach's `clip_progress`, null when none runs.
  static ClipProgress? fromJson(Object? j) {
    if (j is! Map<String, dynamic>) return null;
    return ClipProgress(str(j['label']), int0(j['done']), int0(j['total'], 1));
  }

  /// What it does now.
  final String label;

  /// Steps finished.
  final int done;

  /// Steps in all.
  final int total;

  /// Finished share of the steps, 0 to 1.
  double get fraction => total <= 0 ? 0 : (done / total).clamp(0.0, 1.0);
}

/// The clips of a match's flagged rounds.
extension MatchClips on MatchSummary {
  /// Each flagged round's first-person clip path, null: not recorded yet.
  List<String?> get clips => [
    for (final f in objs(raw['flagged_rounds']))
      if (f['clip'] case final String c when c.isNotEmpty) c else null,
  ];

  /// Why each flagged round's clip is not recorded yet, null once it is.
  List<String?> get clipStatuses => [
    for (final f in objs(raw['flagged_rounds']))
      if (f['clip_status'] case final String c when c.isNotEmpty) c else null,
  ];

  /// The flagged round at [tick] as this state has it: its clip path (null: not
  /// recorded), why not yet, and how far its recording is while one runs.
  ({String? clip, String? status, ClipProgress? progress}) clipAt(int tick) {
    for (final f in objs(raw['flagged_rounds'])) {
      if (int0(f['tick']) != tick) continue;
      final clip = str(f['clip']);
      final status = str(f['clip_status']);
      return (
        clip: clip.isEmpty ? null : clip,
        status: status.isEmpty ? null : status,
        progress: ClipProgress.fromJson(f['clip_progress']),
      );
    }
    return (clip: null, status: null, progress: null);
  }

  /// Whether the coach is recording the view of any flagged round now.
  bool get recordingClips =>
      [for (final f in objs(raw['flagged_rounds'])) f['clip_progress']]
          .any((p) => p != null);
}
