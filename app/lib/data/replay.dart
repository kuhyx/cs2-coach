/// A match as a 2D replay (coach/replay.py, `/api/replay/<id>`).
library;

double _d(Object? v) => (v as num? ?? 0).toDouble();

List<double>? _xy(Object? v) => v is List ? [for (final n in v) _d(n)] : null;

List<Map<String, dynamic>> _maps(Object? v) => [
  for (final e in v as List<dynamic>? ?? const []) e as Map<String, dynamic>,
];

/// One player's state at one sample.
class Pose {
  /// A pose at world ([x], [y], [z]) looking at [yaw] degrees with [hp].
  const new(this.x, this.y, this.z, this.yaw, this.hp);

  /// Reads `[x, y, z, yaw, hp]`; null for a dead or absent player.
  static Pose? fromJson(Object? v) {
    if (v is! List || v.length < 5) return null;
    return Pose(_d(v[0]), _d(v[1]), _d(v[2]), _d(v[3]), _d(v[4]));
  }

  /// World x.
  final double x;

  /// World y.
  final double y;

  /// World z (height; picks the lower radar on two-floor maps).
  final double z;

  /// View direction in degrees, 0 = +x, counter-clockwise.
  final double yaw;

  /// Health 0..100.
  final double hp;
}

/// A kill: who, with what, where both stood.
class Kill {
  /// A kill at [t] seconds into the round.
  const new(
    this.t,
    this.killer,
    this.victim,
    this.weapon,
    this.hs,
    this.k,
    this.v,
  );

  /// Reads one kill.
  factory fromJson(Map<String, dynamic> j) => Kill(
    _d(j['t']),
    '${j['killer'] ?? ''}',
    '${j['victim'] ?? ''}',
    '${j['weapon'] ?? ''}',
    j['hs'] == true,
    _xy(j['k']),
    _xy(j['v']),
  );

  /// Seconds into the round.
  final double t;

  /// The killer's steamid ('' for the world).
  final String killer;

  /// The victim's steamid.
  final String victim;

  /// The weapon.
  final String weapon;

  /// A headshot.
  final bool hs;

  /// Where the killer stood (x, y), when known.
  final List<double>? k;

  /// Where the victim died (x, y), when known.
  final List<double>? v;
}

/// A grenade's burst: smoke, flash, he, fire or decoy.
class Nade {
  /// A [kind] grenade of [by] bursting at [at] (x, y, z), [t] seconds in.
  const new(this.t, this.kind, this.by, this.at);

  /// Reads one grenade.
  factory fromJson(Map<String, dynamic> j) => Nade(
    _d(j['t']),
    '${j['kind'] ?? ''}',
    '${j['by'] ?? ''}',
    _xy(j['at']) ?? const [0, 0, 0],
  );

  /// Seconds into the round.
  final double t;

  /// smoke, flash, he, fire or decoy.
  final String kind;

  /// The thrower's steamid.
  final String by;

  /// Where it burst: x, y and (usually) z.
  final List<double> at;
}

/// The bomb: planted, defused or exploded.
class BombEvent {
  /// The bomb [what] at [t] seconds, at [at] when known.
  const new(this.t, this.what, this.at);

  /// Reads one bomb event.
  factory fromJson(Map<String, dynamic> j) =>
      BombEvent(_d(j['t']), '${j['what'] ?? ''}', _xy(j['at']));

  /// Seconds into the round.
  final double t;

  /// planted, defused or exploded.
  final String what;

  /// Where (x, y), when known.
  final List<double>? at;
}

/// One round: everybody's poses every step and what happened.
class ReplayRound {
  /// A round; see the fields.
  const new({
    required this.number,
    required this.side,
    required this.winner,
    required this.length,
    required this.teams,
    required this.pos,
    required this.kills,
    required this.nades,
    required this.bomb,
    this.tick0,
  });

  /// Reads one round.
  factory fromJson(Map<String, dynamic> j) => ReplayRound(
    number: (j['round'] as num? ?? 0).toInt(),
    side: j['side'] as String?,
    winner: j['winner'] as String?,
    length: _d(j['len_s']),
    tick0: (j['tick0'] as num?)?.toInt(),
    teams: {
      for (final MapEntry(:key, :value)
          in (j['teams'] as Map<String, dynamic>? ?? const {}).entries)
        key: '$value',
    },
    pos: {
      for (final MapEntry(:key, :value)
          in (j['pos'] as Map<String, dynamic>? ?? const {}).entries)
        key: [for (final p in value as List<dynamic>) Pose.fromJson(p)],
    },
    kills: [for (final k in _maps(j['kills'])) Kill.fromJson(k)],
    nades: [for (final n in _maps(j['nades'])) Nade.fromJson(n)],
    bomb: [for (final b in _maps(j['bomb'])) BombEvent.fromJson(b)],
  );

  /// The round number.
  final int number;

  /// kuhy's side, T or CT.
  final String? side;

  /// The winning side, null when unknown.
  final String? winner;

  /// Seconds the round lasted.
  final double length;

  /// The demo tick of its freeze end (its t = 0), null from an older coach.
  final int? tick0;

  /// steamid -> T or CT.
  final Map<String, String> teams;

  /// steamid -> pose per sample (null while dead).
  final Map<String, List<Pose?>> pos;

  /// The kills.
  final List<Kill> kills;

  /// The grenades.
  final List<Nade> nades;

  /// The bomb.
  final List<BombEvent> bomb;
}

/// A whole match's replay.
class Replay {
  /// A replay of [map]; see the fields.
  const new({
    required this.map,
    required this.player,
    required this.step,
    required this.names,
    required this.rounds,
  });

  /// Reads `/api/replay/<id>`.
  factory fromJson(Map<String, dynamic> j) => Replay(
    map: '${j['map'] ?? ''}',
    player: '${j['player'] ?? ''}',
    step: _d(j['step_s'] ?? 0.25),
    names: {
      for (final MapEntry(:key, :value)
          in (j['players'] as Map<String, dynamic>? ?? const {}).entries)
        key: '${(value as Map<String, dynamic>)['name'] ?? key}',
    },
    rounds: [for (final r in _maps(j['rounds'])) ReplayRound.fromJson(r)],
  );

  /// The map, such as de_mirage.
  final String map;

  /// kuhy's steamid.
  final String player;

  /// Seconds between two samples.
  final double step;

  /// steamid -> name.
  final Map<String, String> names;

  /// The rounds in order.
  final List<ReplayRound> rounds;

  /// Where the moment at demo [tick] of flagged round [round] (1-based, as
  /// coach/analyze.py counts) is: (round index, seconds into it). The round
  /// is the one whose span holds the tick, else the one numbered
  /// [round] - 1 (rounds count from 0 here); the time is his own death
  /// within 2 s of the tick's, else the tick's, else (no tick0) his death
  /// there; null when none is known.
  (int, double?) locate(int round, int tick) {
    var i = rounds.indexWhere(
      (r) =>
          r.tick0 != null &&
          tick >= r.tick0! &&
          tick <= r.tick0! + (r.length + 1) * 64,
    );
    if (i < 0) i = rounds.indexWhere((r) => r.number == round - 1);
    if (i < 0) return (0, null);
    final r = rounds[i];
    final at = r.tick0 == null ? null : (tick - r.tick0!) / 64;
    final death = r.kills
        .where(
          (k) => k.victim == player && (at == null || (k.t - at).abs() <= 2),
        )
        .firstOrNull;
    return (i, death?.t ?? at);
  }

  /// [steamid]'s pose in [round] at [t] seconds (between two samples
  /// interpolated), null while dead.
  Pose? poseAt(ReplayRound round, String steamid, double t) {
    final samples = round.pos[steamid];
    if (samples == null || samples.isEmpty || step <= 0) return null;
    final at = (t / step).clamp(0, samples.length - 1).toDouble();
    final i = at.floor();
    final a = samples[i];
    final b = i + 1 < samples.length ? samples[i + 1] : null;
    if (a == null || b == null) return a;
    final f = at - i;
    final turn = ((b.yaw - a.yaw + 540) % 360) - 180;
    return Pose(
      a.x + (b.x - a.x) * f,
      a.y + (b.y - a.y) * f,
      a.z + (b.z - a.z) * f,
      a.yaw + turn * f,
      a.hp + (b.hp - a.hp) * f,
    );
  }
}
