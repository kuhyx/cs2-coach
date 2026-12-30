"""The plan week's hours and the drill gates: stdlib only, so the lock (guard/cs2_guard/_drills.py)
loads this file by itself (coach.today re-exports every name here).
"""
from __future__ import annotations

import math
from datetime import date


def passes(d: dict, v: float) -> bool:
    return v >= d["target"] if d.get("higher") else v <= d["target"]


def gated(s: dict) -> bool:
    """Whether a logged session counts toward its gate: not one whose score says it can't reach it
    (evidence log "countable" false: a lineups session under 5 first throws, coach.nadescore)."""
    log = (s.get("evidence") or {}).get("log")
    return not (isinstance(log, dict) and log.get("countable") is False)


def gate_passed(d: dict, sessions: list[dict], need: int) -> bool:
    """`need` passing sessions in a row, at any point in the drill's history; a session that
    can't reach the gate (gated()) neither passes nor breaks the streak."""
    streak = 0
    for s in sorted((s for s in sessions if s.get("drill") == d["id"] and gated(s)), key=lambda s: s["date"]):
        streak = streak + 1 if passes(d, s["value"]) else 0
        if streak >= need:
            return True
    return False


def live(plan: dict, day: date) -> list[dict]:
    """The drills in play on `day`: never "off" or "warmup", nor before "from" or after "until"."""
    iso = day.isoformat()
    return [d for d in plan["drills"] if not d.get("off") and not d.get("warmup")
            and d.get("from", iso) <= iso <= d.get("until", iso)]


def gates_passed(plan: dict, sessions: list[dict], day: date) -> bool:
    """Every drill in play on `day` has passed its gate: until then the week asks only the plan's
    "games_h_until_gates" of games (kuhy, 2026-12-19: "are you sure we should have a total of 3hr
    of games a week? I still did not master ... all peek drills", then "60 minutes", the gates'
    percentages kept). The lock (guard/cs2_guard/_drills.py) loads this module to judge it."""
    need = plan.get("pass_streak", 3)
    return all(gate_passed(d, sessions, need) for d in live(plan, day))


def games_h(plan: dict, sessions: list[dict], day: date) -> float:
    """The game hours `day`'s plan week asks: its "games_h", at most the plan's "games_h_until_gates"
    while a drill in play has not passed its gate (kuhy, 2026-12-19: 60 minutes a week until then)."""
    h, cap = float(week(plan, day).get("games_h", 0)), plan.get("games_h_until_gates")
    return h if cap is None or gates_passed(plan, sessions, day) else min(h, float(cap))


def week(plan: dict, day: date) -> dict:
    """The plan week `day` falls in: {index, name, drills_h, games_h, review_h, started}. The first is
    the one "start_date" falls in (week_start)."""
    start = date.fromisoformat(plan["start_date"])
    raw = (week_start(plan, day) - week_start(plan, start)).days // 7
    weeks = plan["cycle_weeks"]
    i = max(0, raw) % len(weeks)
    return {"index": i, "started": day >= start, **weeks[i]}


def week_start(plan: dict, day: date) -> date:
    """The Monday of the plan week `day` falls in: weeks run Mon..Sun whatever day "start_date" is
    (kuhy, 2026-12-19: "the week should start from monday and finish at sunday"); the days of the
    first week before "start_date" count as done (today.week_target)."""
    return date.fromordinal(day.toordinal() - day.weekday())


def setting(plan: dict, day: date) -> tuple[float, str] | None:
    """(hours, the day he set them) for `day`'s plan week, from the app's week card ("week_drills_h":
    {week start: {"h", "from"}}; a bare number: set before the week began); None: the plan's own."""
    first = week_start(plan, day).isoformat()
    got = (plan.get("week_drills_h") or {}).get(first)
    if isinstance(got, dict):
        return float(got["h"]), max(first, str(got.get("from") or first))
    return None if got is None else (float(got), first)


def half_up(x: float) -> int:
    """`x` rounded half up (Dart's round() for x >= 0: the app gets the same minutes)."""
    return math.floor(x + 0.5)


def drill_minutes(plan: dict, sessions: list[dict], day: date, mine: bool = True) -> int | None:
    """The drill minutes `day`'s plan week asks (kuhy, 2026-12-19: "I want to do a total of 6 or maybe
    9 hrs of drilling this week ... the plan NEEDS TO adjust to that"): the hours he set for that week
    (setting(); `mine` False: not them), else the week's "drills_h" plus the game hours an open gate
    cuts (games_h), never under its weekly drills' own minutes (fixed_minutes). None: the week names
    no drill hours (the days keep "day_minutes" as they are)."""
    got, w = setting(plan, day) if mine else None, week(plan, day)
    if got is not None:
        asked = half_up(got[0] * 60)
    elif "drills_h" in w:
        asked = half_up((float(w["drills_h"]) + float(w.get("games_h", 0)) - games_h(plan, sessions, day)) * 60)
    else:
        return None
    return max(asked, fixed_minutes(plan, day))  # the weekly drills' own days are never cut


def lock_minutes(plan: dict, sessions: list[dict], day: date, mine: bool = True) -> int | None:
    """What the lock asks of `day`'s plan week: its drill minutes plus its game minutes, no more and no
    less (kuhy, 2026-12-19: "if a lock requires me to do n minutes it should require me to do n minutes
    and that should be it"). None: the week names no drill hours."""
    drills = drill_minutes(plan, sessions, day, mine)
    return None if drills is None else drills + half_up(games_h(plan, sessions, day) * 60)


def shares(plan: dict, day: date, weights: list[float], total: int, base: int) -> list[int]:
    """The 7 days' minutes of `day`'s plan week: `total` over `weights`. Once he set the week's hours
    on a day past its first, the days before it keep their share of `base` (the week as it was) and
    the rest of `total` goes to that day and the ones after it, so a change neither rewrites the days
    behind him nor loses the hours they no longer can take."""
    got = setting(plan, day)
    cut = (date.fromisoformat(got[1]) - week_start(plan, day)).days if got else 0
    if cut <= 0:
        return spread(weights, total)
    head = spread(weights, base)[:cut]
    return head + spread(weights[cut:], max(0, total - sum(head)))


def weekly(d: dict, day: date | None = None) -> tuple[int, int | None] | None:
    """(weekday 0=Mon, minutes) of a drill with its own day every week ("weekly"), else None. Minutes None:
    the drill owns the weekday but not its length (kuhy, 2026-12-21: every drill on its own weekday, "every
    week will be consistent"): the day's share of the week's hours (today.day_minutes), like a rotation day.
    "from" (ISO): its weekday is its own from that day on, so a day already played stays as it was (kuhy,
    2026-12-21: Monday's 80' of flashes); `day` None: judged without it."""
    w = d.get("weekly")
    if not isinstance(w, dict) or (day is not None and day.isoformat() < w.get("from", "")):
        return None
    return int(w["weekday"]), (int(w["minutes"]) if w.get("minutes") is not None else None)


def own_days(plan: dict, day: date) -> dict[int, int]:
    """{weekday: minutes} of the weekly drills in play on `day` with minutes of their own (Rule DM's
    Sunday 90'); a weekly drill without minutes (weekly()) has its weekday only, so its day is no fixed one."""
    return {w[0]: w[1] for d in live(plan, day) if (w := weekly(d, day)) and w[1] is not None}


def fixed_minutes(plan: dict, day: date) -> int:
    """The minutes `day`'s plan week gives its weekly drills' own days."""
    first = week_start(plan, day)
    return sum(own_days(plan, x).get(x.weekday(), 0)
               for x in (date.fromordinal(first.toordinal() + k) for k in range(7)))


def spread(weights: list[float], total: int) -> list[int]:
    """`total` minutes over `weights`, whole minutes that add up to exactly `total` (each share rounded
    on the running sum); all weights 0: nothing."""
    whole = sum(weights)
    if whole <= 0:
        return [0] * len(weights)
    out, run, given = [], 0.0, 0
    for w in weights:
        run += w
        out.append(half_up(total * run / whole) - given)
        given += out[-1]
    return out


def deal(days: list[tuple[str, int, bool]], rest: int, exact: bool) -> dict[str, int]:
    """`rest` minutes over a week's open days, (day, the minutes it needs, whether they are its weekly
    drill's own): those in full, then the others, the earlier first, none over its need. `exact` (`rest`
    is the lock's own count): what is over goes on the last day that needs any, so the days add up to
    `rest` (kuhy, 2026-12-30: "thats 323 minutes ... but 8.6 - 1.9 is 6.7 (!!!)")."""
    out = {x: need for x, need, own in days if own}
    rest, last = rest - sum(out.values()), None
    for x, need, own in days:
        if not own:
            out[x] = max(0, min(need, rest))
            rest, last = rest - out[x], x if need else last
    if exact and last and rest > 0:
        out[last] += rest
    return out


def excuse(plan: dict, day: date, minutes: int, played: int) -> int:
    """`day`'s `minutes` once some are `played`: less what the week did not ask of it when he started it (plan
    "excused", coach.excused), never under what he played. So a day he did in full does not open again (kuhy,
    2026-12-30: Counter-strafe asked 16', he played 16, and an hour later it asked 23 more)."""
    return max(played, minutes - (plan.get("excused") or {}).get(day.isoformat(), 0)) if played else minutes


def missed(behind: list[tuple[str, int]], over: int) -> dict[str, int]:
    """`over` (what the lock wants above all the open days need) as the drills not done on the days `behind`,
    (day, minutes undone): past, or paid by the bank; the first of them first. kuhy, 2026-12-30: Sunday asked 77' of
    Rule DM with 23 left of it ("why? ... I ALREADY did 101 minutes"): 54 were Tuesday's and Wednesday's drills."""
    out = {}
    for x, undone in behind:
        out[x] = give = max(0, min(undone, over))
        over -= give
    return out


def week_asks(filled: dict[date, tuple[int, int, bool]], now: date, rest: int,
              owed: dict[str, int] | None) -> tuple[dict[str, int], dict[str, int]]:
    """(day -> the minutes it asks, day -> those missed on it) of a plan week, {day: (minutes, paid, its weekly
    drill's own)}: the open days (from `now` on; `owed`, the lock's count, given: none its bank pays) by `deal`, the
    others by `missed`: the drills he has begun, then the rest, each the earliest first (kuhy, 2026-12-30: 23' of
    Friday's spray left, yet it read paid and they went to days before it). With the lock's count both together are
    `rest`. A day neither open nor behind asks nothing."""
    def is_open(x: date) -> bool:
        return x >= now and (owed is None or owed.get(x.isoformat()) != 0)
    days = [(x.isoformat(), m - p, own) for x, (m, p, own) in filled.items() if is_open(x)]
    behind = [(x.isoformat(), m - p, p) for x, (m, p, _) in filled.items() if not is_open(x)]
    begun_first = [(x, undone) for x, undone, p in sorted(behind, key=lambda b: not b[2])]
    gone = {} if owed is None else missed(begun_first, rest - sum(need for _, need, _ in days))
    gone = {x: gone[x] for x, _, _ in behind if x in gone}  # by day again
    return deal(days, rest - sum(gone.values()), owed is not None), gone
