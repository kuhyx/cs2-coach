/// The coach's whole state (/api/app/state; coach/gui_data.py).
library;

import 'package:cs2_coach/data/json.dart';
import 'package:cs2_coach/data/live.dart';
import 'package:cs2_coach/data/review.dart';
import 'package:cs2_coach/data/round_guide.dart';
import 'package:cs2_coach/data/round_review.dart';

/// One week of the 3-week cycle: hours of drills, games and review.
class CycleWeek {
  /// A week; see the fields.
  const new(this.name, this.drillsH, this.gamesH, this.reviewH);

  /// Reads one week.
  factory fromJson(Map<String, dynamic> j) => CycleWeek(
    str(j['name']),
    num0(j['drills_h']),
    num0(j['games_h']),
    num0(j['review_h']),
  );

  /// Drill week or game week.
  final String name;

  /// Drill hours.
  final double drillsH;

  /// Game hours.
  final double gamesH;

  /// Review hours.
  final double reviewH;
}

/// A phase of the year plan (months 1-3: Base, ...).
class Phase {
  /// A phase; see the fields.
  const new(this.months, this.name, this.goal, this.target);

  /// Reads one phase.
  factory fromJson(Map<String, dynamic> j) =>
      Phase(str(j['months']), str(j['name']), str(j['goal']), str(j['target']));

  /// Its months, such as `1-3`.
  final String months;

  /// Its name.
  final String name;

  /// What it builds.
  final String goal;

  /// The rating it aims at.
  final String target;
}

/// A drill of the plan.
class Drill {
  /// A drill; see the fields.
  const new({
    required this.id,
    required this.name,
    required this.how,
    required this.where,
    required this.minutes,
    required this.daily,
    required this.gate,
    required this.metric,
    required this.target,
    required this.higher,
    required this.score,
    this.off = false,
    this.warmup = false,
    this.fromDay = '',
    this.untilDay = '',
    this.weeklyDay,
    this.weeklyMinutes = 0,
    this.leadIn = '',
  });

  /// Reads one drill.
  factory fromJson(Map<String, dynamic> j) => Drill(
    id: str(j['id']),
    name: str(j['name']),
    how: str(j['how']),
    where: str(j['where']),
    minutes: int0(j['minutes']),
    daily: j['daily'] == true,
    off: j['off'] != null && j['off'] != false,
    warmup: j['warmup'] == true,
    fromDay: str(j['from']),
    untilDay: str(j['until']),
    weeklyDay: j['weekly'] is Map<String, dynamic>
        ? int0(obj(j['weekly'])['weekday'])
        : null,
    weeklyMinutes: int0(obj(j['weekly'])['minutes']),
    leadIn: str(j['lead_in']),
    gate: str(j['gate']),
    metric: str(j['metric']),
    target: num0(j['target']),
    higher: j['higher'] != false,
    score: str(j['score']),
  );

  /// Its id (strafe, dm, ...).
  final String id;

  /// Its name.
  final String name;

  /// How to do it.
  final String how;

  /// Where it runs.
  final String where;

  /// Minutes per session.
  final int minutes;

  /// Every day, or rotating.
  final bool daily;

  /// Out of the plan (kept for its history).
  final bool off;

  /// A short daily lead-in (flow before strafe), never the focus drill.
  final bool warmup;

  /// Its first plan day (ISO date), '' for always: a drill swapped in from
  /// tomorrow leaves today's pick as it was.
  final String fromDay;

  /// Its last plan day (ISO date), '' for no end.
  final String untilDay;

  /// Live on [day] (ISO date): on or after [fromDay], on or before [untilDay].
  bool liveOn(String day) =>
      (fromDay.isEmpty || fromDay.compareTo(day) <= 0) &&
      (untilDay.isEmpty || day.compareTo(untilDay) <= 0);

  /// Its own day every week (0 = Monday), null when it takes turns.
  final int? weeklyDay;

  /// Its minutes on [weeklyDay].
  final int weeklyMinutes;

  /// The drill played as its first part (flow before strafe), '' for none.
  final String leadIn;

  /// The gate to pass, in words.
  final String gate;

  /// What is measured.
  final String metric;

  /// The gate's number.
  final double target;

  /// Whether higher is better.
  final bool higher;

  /// How it is scored: input, kills_10min, dm, log or self.
  final String score;

  /// Whether [value] meets the gate.
  bool passes(double value) => higher ? value >= target : value <= target;
}

/// The year plan.
class Plan {
  /// A plan; see the fields.
  const new({
    required this.startDate,
    required this.cycleWeeks,
    required this.phases,
    required this.milestones,
    required this.drills,
    required this.passStreak,
    this.dayMinutes = const [],
    this.gamesHUntilGates,
    this.weekDrillsH = const {},
  });

  /// Reads the plan.
  factory fromJson(Map<String, dynamic> j) => Plan(
    startDate: str(j['start_date']),
    cycleWeeks: [for (final w in objs(j['cycle_weeks'])) CycleWeek.fromJson(w)],
    phases: [for (final p in objs(j['phases'])) Phase.fromJson(p)],
    milestones: [
      for (final m in j['milestones'] as List<dynamic>? ?? const [])
        if (m is List && m.length == 2) (num0(m[0]), num0(m[1])),
    ],
    drills: [for (final d in objs(j['drills'])) Drill.fromJson(d)],
    passStreak: int0(j['pass_streak'], 3),
    gamesHUntilGates: switch (j['games_h_until_gates']) {
      final num h => h.toDouble(),
      _ => null,
    },
    dayMinutes: [
      for (final m in j['day_minutes'] as List<dynamic>? ?? const []) int0(m),
    ],
    weekDrillsH: obj(j['week_drills_h']),
  );

  /// The first day (YYYY-MM-DD).
  final String startDate;

  /// The repeating weeks.
  final List<CycleWeek> cycleWeeks;

  /// The phases of the year.
  final List<Phase> phases;

  /// (months from the start, rating) points.
  final List<(double, double)> milestones;

  /// The drills in plan order.
  final List<Drill> drills;

  /// Passing sessions in a row that pass a gate.
  final int passStreak;

  /// The game hours a week asks at most while a drill's gate is open, null:
  /// no cap (kuhy, 2026-12-19: "60 minutes" until the drills pass).
  final double? gamesHUntilGates;

  /// His drill hours per plan week (coach/weekhours.py setting).
  final Map<String, dynamic> weekDrillsH;

  /// The one drill's minutes per weekday, Mon..Sun (empty: the drill's own).
  final List<int> dayMinutes;

  /// The drill [id], null when the plan has none.
  Drill? drill(String id) {
    for (final d in drills) {
      if (d.id == id) return d;
    }
    return null;
  }
}

/// A logged drill session.
class Session {
  /// A session; see the fields.
  const new(
    this.drill,
    this.date,
    this.value, {
    this.verified = false,
    this.map = '',
    this.index = -1,
    this.forDay = '',
    this.minutes = 0,
    this.gated = true,
  });

  /// Reads one session.
  factory fromJson(Map<String, dynamic> j) => Session(
    str(j['drill']),
    str(j['date']),
    num0(j['value']),
    verified: j['verified'] == true,
    map: str(j['map']),
    index: int0(j['_i'], -1),
    forDay: str(j['for']),
    minutes: int0(switch (j['evidence']) {
      final Map<String, dynamic> e => e['active_min'],
      _ => null,
    }),
    gated: switch (j['evidence']) {
      {'log': {'countable': false}} => false,
      _ => true,
    },
  );

  /// The drill's id.
  final String drill;

  /// Its day.
  final String date;

  /// Its result.
  final double value;

  /// Confirmed by the game.
  final bool verified;

  /// The map, '' when none.
  final String map;

  /// Its index in tracker.json (for delete).
  final int index;

  /// The later plan day it was played for ('' when for [date]).
  final String forDay;

  /// Active minutes the game saw, 0 when unknown (older or typed rows).
  final int minutes;

  /// Counts toward its gate: false when its score says it can't reach it
  /// (evidence log "countable" false: a lineups session under 5 first
  /// throws, coach.nadescore); then it neither passes nor breaks the streak
  /// (coach.today.gated).
  final bool gated;

  /// The plan day it counts for: [forDay], else the day played.
  String get planDay => forDay.isEmpty ? date : forDay;
}

/// A rating entered by kuhy.
class Rating {
  /// [rating] on [date].
  const new(this.date, this.rating, this.index);

  /// Reads one rating.
  factory fromJson(Map<String, dynamic> j) =>
      Rating(str(j['date']), num0(j['rating']), int0(j['_i'], -1));

  /// The day.
  final String date;

  /// The Premier rating.
  final double rating;

  /// Its index (for delete).
  final int index;
}

/// A metric's target (report.py).
class Target {
  /// A target of [target], [higher] better, called [label].
  const new(this.target, this.higher, this.label);

  /// Reads one target.
  factory fromJson(Map<String, dynamic> j) =>
      Target(num0(j['target']), j['higher'] != false, str(j['label']));

  /// The number.
  final double target;

  /// Whether higher is better.
  final bool higher;

  /// What it means.
  final String label;

  /// Relative distance to the target; above 0 is short of it.
  double gap(double value) => target == 0
      ? 0
      : higher
      ? (target - value) / target
      : (value - target) / target;
}

Map<String, Target> _targets(Object? v) => {
  for (final MapEntry(:key, :value) in obj(v).entries)
    key: Target.fromJson(obj(value)),
};

/// One played match's report, without its heavy map data.
class MatchSummary {
  /// A match report [raw].
  const new(this.raw);

  /// Every metric as the coach sent it.
  final Map<String, dynamic> raw;

  /// Its id (the demo's name).
  String get id => str(raw['_id']);

  /// Its day.
  String get date => str(raw['_date']);

  /// The map.
  String get map => str(raw['map']);

  /// Rounds played.
  int get rounds => int0(raw['rounds']);

  /// Its length in minutes (coach/analyze.py), 0 when unknown.
  int get minutes => int0(raw['minutes']);

  /// [key] as a number, null when missing.
  double? metric(String key) => numOrNull(raw[key]);

  /// The verdict's one-line summary, '' when none.
  String get summary => str(obj(raw['verdict'])['summary']);

  /// What went well.
  List<String> get good => strs(obj(raw['verdict'])['good']);

  /// What went wrong: (text, drill id).
  List<(String, String)> get bad => [
    for (final b in objs(obj(raw['verdict'])['bad']))
      (str(b['text']), str(b['drill'])),
  ];

  /// Rounds worth a look: (round, place, why, the console command that
  /// jumps the demo there, such as `demo_gototick 12615`).
  List<(int, String, String, String)> get flagged => [
    for (final f in objs(raw['flagged_rounds']))
      (int0(f['round']), str(f['place']), str(f['why']), str(f['cmd'])),
  ];

  /// Each flagged round's guided review (coach/roundguide.py), null: none.
  List<RoundGuide?> get guides => [
    for (final f in objs(raw['flagged_rounds']))
      RoundGuide.fromJson(f['guide']),
  ];

  /// Each flagged round's first-person clip path, null: not recorded yet.
  List<String?> get clips => [
    for (final f in objs(raw['flagged_rounds']))
      if (f['clip'] case final String c when c.isNotEmpty) c else null,
  ];

  /// Each flagged moment once, as (tick, round): what a review is matched on.
  List<(int, int)> get flaggedKeys => {
    for (final f in objs(raw['flagged_rounds']))
      (int0(f['tick']), int0(f['round'])),
  }.toList();

  /// Where he died, most first.
  List<(String, int)> get deathPlaces {
    final out = [
      for (final MapEntry(:key, :value) in obj(raw['death_places']).entries)
        (key, int0(value)),
    ]..sort((a, b) => b.$2.compareTo(a.$2));
    return out;
  }
}

/// Everything the app shows.
class CoachState {
  /// A state; see the fields.
  const new({
    required this.plan,
    required this.sessions,
    required this.ratings,
    required this.matches,
    required this.matchTargets,
    required this.today,
    required this.active,
    required this.reviews,
    this.inputs = const [],
    this.inputTargets = const {},
    this.resume = const {},
    this.owed = const {},
    this.played = const {},
    this.roundReviews = const [],
  });

  /// Reads /api/app/state.
  factory fromJson(Map<String, dynamic> j) => CoachState(
    plan: Plan.fromJson(obj(j['plan'])),
    sessions: [for (final s in objs(j['sessions'])) Session.fromJson(s)],
    ratings: [for (final r in objs(j['ratings'])) Rating.fromJson(r)],
    matches: [for (final m in objs(j['matches'])) MatchSummary(m)],
    matchTargets: _targets(obj(j['targets'])['match']),
    today: str(j['today']),
    active: j['active'] is Map<String, dynamic>
        ? Live.fromJson(obj(j['active']))
        : null,
    reviews: [for (final r in objs(j['reviews'])) Review.fromJson(r)],
    inputs: [for (final i in objs(j['inputs'])) InputLog(i)],
    inputTargets: _targets(obj(j['targets'])['input']),
    resume: {
      for (final d in j['resume'] is List ? j['resume'] as List : const [])
        if (d is String) d,
    },
    owed: {
      for (final d in objs(j['lock']))
        if (d['day'] is String) d['day'] as String: int0(d['owed']),
    },
    played: {
      for (final e in obj(j['played']).entries)
        e.key: {
          for (final m in obj(e.value).entries)
            if (m.value is num) m.key: (m.value as num).round(),
        },
    },
    roundReviews: [
      for (final r in objs(j['match_reviews'])) RoundReview.fromJson(r),
    ],
  );

  /// The plan.
  final Plan plan;

  /// Logged sessions, oldest first.
  final List<Session> sessions;

  /// Entered ratings.
  final List<Rating> ratings;

  /// Match reports, oldest first.
  final List<MatchSummary> matches;

  /// Match metric -> target.
  final Map<String, Target> matchTargets;

  /// The coach's today (YYYY-MM-DD).
  final String today;

  /// The running drill, null when none.
  final Live? active;

  /// Claude's session reviews, newest first.
  final List<Review> reviews;

  /// The keyboard recorder's practice logs, oldest first.
  final List<InputLog> inputs;

  /// Practice metric -> target.
  final Map<String, Target> inputTargets;

  /// Drills whose last session today crashed: Start picks them up where they
  /// stopped, for the day's minutes left ([todayPlan]: the crashed one's are
  /// in [played], like any session's).
  final Set<String> resume;

  /// Day (YYYY-MM-DD) -> minutes the lock (cs2-guard) still wants for it, today
  /// and the 6 days after; a day not here owes nothing more.
  final Map<String, int> owed;

  /// Plan day -> drill -> minutes short sessions already paid the lock for it
  /// (the coach's "played"): they come off that day's drill ([todayPlan]).
  final Map<String, Map<String, int>> played;

  /// The match rounds he reviewed, oldest first.
  final List<RoundReview> roundReviews;
}

/// One practice log: what the keys did at each first shot.
class InputLog {
  /// A log [raw].
  const new(this.raw);

  /// Every metric as the coach sent it.
  final Map<String, dynamic> raw;

  /// Its day.
  String get date => str(raw['_date']);

  /// First shots seen.
  int get firstShots => int0(raw['first_shots']);

  /// [key] as a number, null when missing.
  double? metric(String key) => numOrNull(raw[key]);
}
