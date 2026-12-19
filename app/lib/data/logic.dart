/// The training logic the screens compute (coach/today.py is its Python twin).
library;

import 'dart:math' as math;

import 'package:cs2_coach/data/state.dart';
import 'package:cs2_coach/data/weekhours.dart';

const _monthDays = 30.44;

/// The day number of [iso] (YYYY-MM-DD), days since 1970-01-01.
int dayNumber(String iso) =>
    DateTime.parse('${iso}T00:00:00Z').millisecondsSinceEpoch ~/ 86400000;

/// The YYYY-MM-DD of day number [n].
String isoFromDay(int n) => DateTime.fromMillisecondsSinceEpoch(
  n * 86400000,
  isUtc: true,
).toIso8601String().substring(0, 10);

/// Where today sits in the plan.
class CycleInfo {
  /// See the fields.
  const new({
    required this.started,
    required this.daysToStart,
    required this.day,
    required this.cycle,
    required this.cycleWeek,
    required this.week,
    required this.weekStart,
    required this.weekEnd,
    required this.month,
    required this.phase,
    required this.yearShare,
  });

  /// Whether the plan has begun.
  final bool started;

  /// Days until it begins.
  final int daysToStart;

  /// Days since it began.
  final int day;

  /// 1-based cycle.
  final int cycle;

  /// 0-based week in the cycle.
  final int cycleWeek;

  /// This week of the cycle, null for a plan without weeks.
  final CycleWeek? week;

  /// This week's first day.
  final String weekStart;

  /// This week's last day.
  final String weekEnd;

  /// 1..12.
  final int month;

  /// This month's phase, null for a plan without phases.
  final Phase? phase;

  /// 0..1 of the year done.
  final double yearShare;
}

/// The phase of [month] (the last when none covers it).
int phaseIndexForMonth(List<Phase> phases, int month) {
  final i = phases.indexWhere((p) {
    final ends = p.months.split('-').map(int.tryParse).toList();
    final a = ends.first ?? 0;
    final b = ends.length > 1 ? ends[1] ?? a : a;
    return month >= a && month <= b;
  });
  return i < 0 ? phases.length - 1 : i;
}

/// The Monday of day number [n]'s week.
int mondayOf(int n) => n - (n + 3) % 7;

/// Where [today] sits in [plan].
CycleInfo cycleInfo(Plan plan, String today) {
  final raw = dayNumber(today) - dayNumber(plan.startDate);
  final day = math.max(0, raw);
  final weeks = plan.cycleWeeks.length;
  // weeks run Mon..Sun whatever day the plan starts (kuhy, 2026-12-19: "the
  // week should start from monday and finish at sunday"; coach/weekhours.py)
  final start = mondayOf(dayNumber(today));
  final first = mondayOf(dayNumber(plan.startDate));
  final weekNo = math.max(0, (start - first) ~/ 7);
  final cycleWeek = weeks == 0 ? 0 : weekNo % weeks;
  final month = math.min(12, (day / _monthDays).floor() + 1);
  final phase = phaseIndexForMonth(plan.phases, month);
  return CycleInfo(
    started: raw >= 0,
    daysToStart: math.max(0, -raw),
    day: day,
    cycle: weeks == 0 ? 1 : weekNo ~/ weeks + 1,
    cycleWeek: cycleWeek,
    week: weeks == 0 ? null : plan.cycleWeeks[cycleWeek],
    weekStart: isoFromDay(start),
    weekEnd: isoFromDay(start + 6),
    month: month,
    phase: phase < 0 ? null : plan.phases[phase],
    yearShare: math.min(1, day / 365),
  );
}

/// A drill's gate: its sessions and the passing streak.
class GateStatus {
  /// See the fields.
  const new(this.sessions, this.streak, this.passedOn, this.last, this.best);

  /// The drill's sessions, oldest first.
  final List<Session> sessions;

  /// Passing sessions in a row at the end.
  final int streak;

  /// The day the gate was passed, null while not.
  final String? passedOn;

  /// The last result.
  final double? last;

  /// The best result.
  final double? best;

  /// Whether the gate is passed.
  bool get passed => passedOn != null;
}

/// [drill]'s gate over [sessions], passed after [need] in a row.
GateStatus gateStatus(Drill drill, List<Session> sessions, int need) {
  final mine = sessions.where((s) => s.drill == drill.id).toList()
    ..sort((a, b) => a.date.compareTo(b.date));
  var streak = 0;
  String? passedOn;
  for (final s in mine.where((s) => s.gated)) {
    streak = drill.passes(s.value) ? streak + 1 : 0;
    if (streak >= need && passedOn == null) passedOn = s.date;
  }
  final vals = [for (final s in mine) s.value];
  return GateStatus(
    mine,
    streak,
    passedOn,
    vals.isEmpty ? null : vals.last,
    vals.isEmpty ? null : vals.reduce(drill.higher ? math.max : math.min),
  );
}

/// The game hours [day]'s week asks: its [CycleWeek.gamesH], at most
/// [Plan.gamesHUntilGates] while a drill live on [day] has not passed its
/// gate (coach/today.py games_h; the lock asks the same).
double gamesHours(Plan plan, List<Session> sessions, String day) {
  final h = cycleInfo(plan, day).week?.gamesH ?? 0;
  final cap = plan.gamesHUntilGates;
  if (cap == null) return h;
  final open = plan.drills.any(
    (d) =>
        !d.off &&
        !d.warmup &&
        d.liveOn(day) &&
        !gateStatus(d, sessions, plan.passStreak).passed,
  );
  return open ? math.min(h, cap) : h;
}

/// One drill on today's list.
class TodayItem {
  /// See the fields.
  const new(
    this.drill,
    this.minutes, {
    required this.focus,
    required this.maintenance,
    required this.done,
    this.owed = 0,
    this.played = 0,
    this.drilled = false,
    this.full = 0,
  });

  /// The drill.
  final Drill drill;

  /// Its gate is still open.
  final bool focus;

  /// Its gate is passed: kept sharp.
  final bool maintenance;

  /// Minutes today.
  final int minutes;

  /// Played for this day, and the lock wants nothing more for it.
  final bool done;

  /// Minutes the lock still wants for this day.
  final int owed;

  /// Minutes sessions already played for it (off [minutes]).
  final int played;

  /// Its drill is logged for this day: no session for it again, even while
  /// the lock still wants minutes ([owed]; any drill pays those).
  final bool drilled;

  /// The day's minutes before any [played].
  final int full;
}

/// Exactly one drill a day (kuhy, 2026-12-17: "too much context switching"):
/// [day]'s drill, its minutes and every live drill's gate (coach/today.py
/// pick). A drill with its own weekday ([Drill.weeklyDay]: Rule DM every
/// Sunday, 90′, "EVERY WEEK ALWAYS ... not swapped") has that day at its own
/// minutes; on the other days the drills whose gate is still open take turns
/// (all passed: every drill, as maintenance), never an off or warm-up one, nor
/// one before its [Drill.fromDay] or after its [Drill.untilDay]. As
/// many of them as rotation days a week (or a multiple): each lap moves on a
/// day, so no drill keeps one weekday's length ([turnOn]). The day's minutes:
/// [dayMinutesOf]. A day he played ahead for keeps that
/// drill: the last session for [day] ([Session.forDay]) of a live rotation
/// drill, gate passed or not, never a weekly one (kuhy, 2026-12-19: 85′ of
/// Peeks played for Saturday, then new drills moved it to Smoke lineups).
(Drill, int, Map<String, bool>)? pickDrill(
  Plan plan,
  List<Session> sessions,
  String day,
) {
  final live = [
    for (final d in plan.drills)
      if (!d.off && !d.warmup && d.liveOn(day)) d,
  ];
  // before the plan: its week's days there count as done (weekTarget)
  if (day.compareTo(plan.startDate) < 0) return null;
  final fixed = {for (final d in live) ?d.weeklyDay: d};
  final pool = [
    for (final d in live)
      if (d.weeklyDay == null) d,
  ];
  final passed = {
    for (final d in live) d.id: gateStatus(d, sessions, plan.passStreak).passed,
  };
  final open = [
    for (final d in pool)
      if (!passed[d.id]!) d,
  ];
  final turns = open.isEmpty ? pool : open;
  if (fixed[weekday0(day)] case final w?) return (w, w.weeklyMinutes, passed);
  final ahead = [
    for (final s in sessions)
      if (s.forDay == day)
        for (final d in pool)
          if (d.id == s.drill) d,
  ];
  final mins = dayMinutesOf(plan, sessions, day);
  if (ahead.isNotEmpty) return (ahead.last, mins ?? ahead.last.minutes, passed);
  if (turns.isEmpty) return null;
  final d = turnOn(plan, sessions, day, turns, fixed.keys.toSet());
  return (d, mins ?? d.minutes, passed);
}

/// The 7 days, Mon..Sun, of the plan week [day] falls in (coach/today.py
/// week_days).
List<String> weekDays(Plan plan, String day) {
  final first = mondayOf(dayNumber(day));
  return [for (var k = 0; k < 7; k++) isoFromDay(first + k)];
}

/// The drill minutes of [day]'s plan week that count as done: the shares of
/// its days before the plan's start (kuhy, 2026-12-19: "If I started it on
/// ... Tuesday count monday as if it was done"). The week card adds them to
/// the played count, so its target stays the week's own hours ("why did you
/// move this drill week drills cap to 6.8 hours? ... why do those caps not
/// sum up to 10hrs in total?"; coach/today.py week_credit).
int weekCredit(Plan plan, List<Session> sessions, String day) {
  var before = 0;
  for (final x in weekDays(plan, day)) {
    if (x.compareTo(plan.startDate) >= 0) break;
    before +=
        ownDays(plan, x)[weekday0(x)] ?? dayMinutesOf(plan, sessions, x) ?? 0;
  }
  return before;
}

/// The drill minutes [day]'s plan week still asks of its days: [drillMinutes]
/// less [weekCredit]; null: no drill hours (coach/today.py week_target).
int? weekTarget(Plan plan, List<Session> sessions, String day) {
  final total = drillMinutes(plan, sessions, day);
  return total == null ? null : total - weekCredit(plan, sessions, day);
}

/// The drill minutes played for [day]'s plan week, every drill but the
/// match: the week card's count (coach/today.py week_played).
int weekPlayed(Plan plan, String day, Map<String, Map<String, int>> played) => [
  for (final x in weekDays(plan, day))
    for (final e in (played[x] ?? const <String, int>{}).entries)
      if (e.key != 'match') e.value,
].fold(0, (a, b) => a + b);

/// [day]'s drill, its minutes, the gates and its minutes paid: only the
/// drill's own minutes in the plan week count, its earlier days first
/// (coach/today.py _own).
(Drill, int, Map<String, bool>, int)? _own(
  Plan plan,
  List<Session> sessions,
  String day,
  Map<String, Map<String, int>> played,
) {
  final got = pickDrill(plan, sessions, day);
  if (got == null) return null;
  final (d, minutes, passed) = got;
  final week = weekDays(plan, day);
  var pool = week.fold(0, (n, x) => n + (played[x]?[d.id] ?? 0));
  for (final x in week.takeWhile((x) => x != day)) {
    if (pickDrill(plan, sessions, x) case (final e, final m, _)
        when e.id == d.id) {
      pool -= math.min(pool, m);
    }
  }
  return (d, minutes, passed, math.min(pool, minutes));
}

/// [day]'s one drill ([pickDrill]). Only that drill's own minutes count for
/// it (kuhy, 2026-12-18: "if I did drill A minutes for given week (no matter
/// on what day) I should only be granted drill A minutes"; Saturday's Peek
/// your lost duels read done from a Rule DM session). [played] (day -> drill
/// -> minutes): the drill's minutes in the plan week, whatever day they were
/// for, fill its days of that week in order; this day's share comes off its
/// minutes, exactly the rest left (kuhy: Rule DM 90′, 44 played: 46′; 88: 2′:
/// "use THE SAME EXACT LOGIC EVERYWHERE", 2026-12-18).
/// Drilled: its minutes are all played, not offered again ("I see rule
/// deathmatch as already done ... 90/90′ done"); a session for the day short
/// of them is not ("88/90′ done, so is it DONE or is it 88/90 with 2 minutes
/// remaining?"). The days from [now] (today; default [today]) to the
/// week's end never ask more in all than the week still misses
/// ([weekTarget] less [weekPlayed]; kuhy, 2026-12-19: "I have 7.3/8 hr done
/// so I am missing ... 42 minutes in total ... tomorrow play ahead shows 0
/// minutes"). Done: drilled, and the lock
/// wants nothing more for it ([owed], from the coach's "lock"): 5 minutes
/// played ahead for Saturday aren't Saturday done while the lock still asks
/// its 130 (kuhy, 2026-12-17).
List<TodayItem> todayPlan(
  Plan plan,
  List<Session> sessions,
  String today, {
  Map<String, int> owed = const {},
  Map<String, Map<String, int>> played = const {},
  String? now,
}) {
  final got = _own(plan, sessions, today, played);
  if (got == null) return [];
  final (d, minutes, passed, paid) = got;
  var asked = minutes - paid;
  final from = now ?? today;
  final target = weekTarget(plan, sessions, today);
  if (target != null &&
      from.compareTo(today) <= 0 &&
      !ownDays(plan, today).containsKey(weekday0(today))) {
    // the days from [now] on never ask more in all than the week still
    // misses: the weekly drills' own days in full, then the earlier days
    var missing = target - weekPlayed(plan, today, played);
    for (final x in weekDays(plan, today)) {
      if (x.compareTo(from) < 0 || x == today) continue;
      final own = ownDays(plan, x).containsKey(weekday0(x));
      if (x.compareTo(today) > 0 && !own) continue;
      if (_own(plan, sessions, x, played) case (_, final m, _, final p)) {
        missing -= m - p;
      }
    }
    asked = math.max(0, math.min(asked, missing));
  }
  return [
    TodayItem(
      d,
      asked,
      played: paid,
      focus: !passed[d.id]!,
      maintenance: passed[d.id]!,
      done: (owed[today] ?? 0) == 0 && asked == 0,
      owed: owed[today] ?? 0,
      drilled: asked == 0,
      full: minutes,
    ),
  ];
}

/// The weekday of [iso], 0 = Monday (coach/today.py's date.weekday()).
int weekday0(String iso) => (dayNumber(iso) + 3) % 7;

/// How many rotation days (weekdays not in [fixed]) lie from [start] to [day]
/// (coach/today.py rotation_index).
int rotationIndex(String start, String day, Set<int> fixed) {
  final days = math.max(0, dayNumber(day) - dayNumber(start));
  var rest = 0;
  for (var k = 0; k < days % 7; k++) {
    if (!fixed.contains((dayNumber(start) + k + 3) % 7)) rest++;
  }
  return days ~/ 7 * (7 - fixed.length) + rest;
}

/// How many days after today the plan can be played ahead (coach/today.py
/// AHEAD_DAYS).
const aheadDays = 6;

/// The next [aheadDays] days with drills: (ISO day, items). A drilled one
/// ([TodayItem.drilled]) stays listed, shown done (kuhy, 2026-12-18: "I see
/// rule deathmatch as already done (maybe a checkmark ...)").
List<(String, List<TodayItem>)> aheadPlan(
  Plan plan,
  List<Session> sessions,
  String today, {
  Map<String, int> owed = const {},
  Map<String, Map<String, int>> played = const {},
}) => [
  for (var n = 1; n <= aheadDays; n++)
    if (isoFromDay(dayNumber(today) + n) case final day
        when todayPlan(
          plan,
          sessions,
          day,
          owed: owed,
          played: played,
          now: today,
        ).isNotEmpty)
      (
        day,
        todayPlan(plan, sessions, day, owed: owed, played: played, now: today),
      ),
];

/// The mean of [xs], null when empty.
double? mean(Iterable<double> xs) =>
    xs.isEmpty ? null : xs.reduce((a, b) => a + b) / xs.length;

/// A match metric against its target.
class Weakness {
  /// See the fields.
  const new(this.key, this.target, this.value, this.before);

  /// The metric.
  final String key;

  /// Its target.
  final Target target;

  /// The mean of the recent matches.
  final double value;

  /// The mean of the matches before them, null when none.
  final double? before;

  /// Relative distance to the target; above 0 is short.
  double get gap => target.gap(value);
}

/// Every targeted metric over the last [window] matches, worst first.
List<Weakness> weaknesses(
  List<MatchSummary> matches,
  Map<String, Target> targets, {
  int window = 10,
}) {
  final n = matches.length;
  final recent = matches.sublist(math.max(0, n - window));
  final prev = matches.sublist(math.max(0, n - 2 * window), n - recent.length);
  Iterable<double> values(List<MatchSummary> ms, String key) => [
    for (final m in ms) ?m.metric(key),
  ];
  final out = <Weakness>[
    for (final MapEntry(:key, :value) in targets.entries)
      if (mean(values(recent, key)) case final v?)
        Weakness(key, value, v, mean(values(prev, key))),
  ]..sort((a, b) => b.gap.compareTo(a.gap));
  return out;
}

/// The rating the plan expects on [iso] (linear between milestones).
double expectedRating(Plan plan, String iso) {
  final start = dayNumber(plan.startDate);
  final pts = [
    for (final (m, r) in plan.milestones)
      ((start + m * _monthDays).roundToDouble(), r),
  ];
  if (pts.isEmpty) return 0;
  final x = dayNumber(iso).toDouble();
  if (x <= pts.first.$1) return pts.first.$2;
  for (var i = 1; i < pts.length; i++) {
    if (x <= pts[i].$1) {
      final (ax, ay) = pts[i - 1];
      final (bx, by) = pts[i];
      return (ay + (by - ay) * (x - ax) / (bx - ax)).roundToDouble();
    }
  }
  return pts.last.$2;
}

/// de_mirage -> MIR.
String mapCode(String map) {
  final short = map.replaceFirst(RegExp('^(de|cs|ar)_'), '');
  return short.substring(0, math.min(3, short.length)).toUpperCase();
}

/// de_mirage -> Mirage.
String mapName(String map) {
  final short = map.replaceFirst(RegExp('^(de|cs|ar)_'), '');
  return short.isEmpty ? map : short[0].toUpperCase() + short.substring(1);
}
