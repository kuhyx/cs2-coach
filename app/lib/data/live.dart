/// The running drill session (/api/live, the state's `active`).
library;

import 'package:cs2_coach/data/json.dart';

/// What the game confirmed so far.
class Evidence {
  /// Evidence; see the fields.
  const new(this.raw);

  /// The coach's evidence object.
  final Map<String, dynamic> raw;

  bool _b(String k) => raw[k] == true;

  /// Seconds since the start.
  int get elapsed => int0(raw['elapsed_s']);

  /// Active minutes on the map.
  double get activeMin => num0(raw['active_min']);

  /// Minutes needed.
  double get needMin => num0(raw['need_min']);

  /// Shots fired.
  int get shots => int0(raw['shots']);

  /// Shots needed.
  int get needShots => int0(raw['need_shots']);

  /// What counts as a shot: 'Shots' (clicks), or the coach's `shots_of`,
  /// 'Sprays' in the spray drill (whole sprays, not clicks).
  String get shotsLabel => switch (raw['shots_of']) {
    final String s when s.isNotEmpty => s[0].toUpperCase() + s.substring(1),
    _ => 'Shots',
  };

  /// Kills.
  int get kills => int0(raw['kills']);

  /// CS2 runs.
  bool get cs2 => _b('cs2');

  /// The game link (GSI) talks.
  bool get gsi => _b('gsi');

  /// On the drill's map.
  bool get onMap => _b('on_map');

  /// Enough time.
  bool get okTime => _b('ok_time');

  /// Enough shots.
  bool get okShots => _b('ok_shots');

  /// The session counts.
  bool get verified => _b('verified');

  /// The measured score so far, null when none.
  double? get score => numOrNull(raw['score']);

  /// The coach wants a typed result.
  bool get askScore => _b('ask_score');

  /// A DM block's maps played (coach/dmmaps.py): "5/9" of the weekly block,
  /// else the session's maps of 9 minutes or more, "2".
  String get dmMaps {
    final rules = obj(raw['rules']);
    final week = obj(rules['weekly']);
    if (week.isNotEmpty) return '${int0(week['played'])}/${int0(week['of'])}';
    final maps = objs(rules['maps']).where((m) => num0(m['min']) * 60 >= 540);
    return '${maps.length}';
  }
}

/// A drill session in progress.
class Live {
  /// A session; see the fields.
  const new({
    required this.drill,
    required this.started,
    required this.target,
    required this.stage,
    required this.evidence,
    this.block = '',
    this.rung = '',
    this.wait = '',
  });

  /// Reads the coach's live object.
  factory fromJson(Map<String, dynamic> j) => Live(
    drill: str(j['drill']),
    started: num0(j['started']),
    target: str(j['mode'] ?? j['map']),
    stage: str(j['stage']),
    evidence: Evidence(obj(j['evidence'])),
    block: switch (j['block']) {
      [final int n, final int of] => '$n/$of',
      _ => '',
    },
    rung: str(j['rung']),
    wait: str(j['wait']),
  );

  /// The drill's id.
  final String drill;

  /// Unix time it started.
  final double started;

  /// The map or mode.
  final String target;

  /// run, or score (verified, waiting for the typed result).
  final String stage;

  /// What the game confirmed.
  final Evidence evidence;

  /// A long day in blocks (coach/blocks.py): which one this is, "1/4"; '' for
  /// a session that is the whole day.
  final String block;

  /// The spray ladder's rung to do now as one sentence (coach/rmnow.py), ''
  /// in every other drill.
  final String rung;

  /// What a start is waiting for as one sentence (coach/startwait.py), ''
  /// once he has been on the map.
  final String wait;
}
