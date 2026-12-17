/// The coach's health (/api/health): CS2's install, the background services,
/// the demos it has, and the locks that stepped back for a Claude test. The
/// web GUI's top bar showed these; the app shows them on the phone and the
/// desktop alike.
library;

import 'package:cs2_coach/data/json.dart';

/// The background services and what they are called.
const serviceNames = {
  'cs2-coach-inputrec.service': 'Input recorder',
  'cs2-coach-ingest.path': 'Demo watcher',
  'cs2-coach-report.timer': 'Weekly report timer',
};

/// One look at the coach's health.
class Health {
  /// A health; see the fields.
  const new({
    required this.cs2Present,
    required this.cs2Ready,
    required this.cs2Pct,
    required this.units,
    required this.demos,
    required this.releaseActive,
    required this.lastRelease,
  });

  /// Reads /api/health.
  factory fromJson(Map<String, dynamic> j) {
    final cs2 = obj(j['cs2']);
    final units = obj(j['units']);
    final rel = obj(j['releases']);
    final recent = objs(rel['recent']);
    return Health(
      cs2Present: cs2['present'] == true,
      cs2Ready: cs2['ready'] == true,
      cs2Pct: num0(cs2['pct']),
      units: {for (final k in serviceNames.keys) k: units[k] == true},
      demos: int0(j['demos']),
      releaseActive: rel['active'] == true,
      lastRelease: recent.isEmpty ? null : str(recent.last['text']),
    );
  }

  /// CS2 is installed (maybe still downloading).
  final bool cs2Present;

  /// CS2 is fully downloaded.
  final bool cs2Ready;

  /// How much of CS2 is downloaded, 0..100.
  final double cs2Pct;

  /// Each service of [serviceNames]: running.
  final Map<String, bool> units;

  /// Demos the coach has.
  final int demos;

  /// A lock steps back for a Claude test right now.
  final bool releaseActive;

  /// The last lock release's text, null when there was none.
  final String? lastRelease;

  /// What is wrong, for the badge: CS2 not ready, a service down.
  int get problems => (cs2Ready ? 0 : 1) + units.values.where((u) => !u).length;
}
