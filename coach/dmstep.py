"""Rule deathmatch under "tap": a moving target per map that steps down (review 1797531901: the
15 % limit is a cliff from where he is, 26 to 41 % moving first shots all day, and the live warning
at 15 % fired all session without effect). The session's check stays at 15 % (dmdrill.MOVING_MAX);
each map gets a reachable target of its own to beat:

  map 1        min(CAP, his last DM session's moving first shots - STEP): the last one before
               this session that measured them (coach.dmrule.session) over at least
               MIN_FIRST_SHOTS first shots (review 1798637763: a partial's 27 moved nothing),
               CAP with none
  each next    the map before's moving share - STEP (a map that judged nothing passes its
               target on)
  either way   never under FLOOR, the session's 15 %: no step goes past the gate

mark(): each map of rules["maps"] gets "target" (whole %) and "step_kept": its moving share at or
under the target as the strip rounds it; None (not judged) under JUDGE_S live, under MIN_SHOTS
first shots, with no kill on it (coach.dmnokill), or with an offline game in the session.
coach.dmrule.counter_hard counts these maps in a row instead of whole sessions.
live(): the strip line on the map from his first spawn, "Map 2 target: ≤ 25 % moving · now 31 %"
("now" from the map's RUN_N-th first shot, as the session's running share).
line(): the review line's "; steps kept 2/4: ≤ 25/26/21/16 %".
"""
from __future__ import annotations

from coach import dmnokill
from coach.dmmaps import JUDGE_S
from coach.dmrule import MIN_FIRST_SHOTS, session
from coach.dmrun import RUN_N
from coach.report import TARGETS

CAP = 25                      # % moving: map 1's target at most
STEP = 5                      # % under the map before's (or the last session's) moving share
FLOOR = round(TARGETS["moving_first_shots_pct"][0])  # the session's limit: the lowest target
MIN_SHOTS = 20                # first shots on a map: fewer, its step is not judged


def last(a: dict, past: list[dict]) -> float | None:
    """His last DM session's moving first shots before this one (any end) over at least
    MIN_FIRST_SHOTS first shots, None: none."""
    for h in reversed(past):
        if h.get("drill") == "dm" and h.get("started", 0) < a.get("started", 0):
            ev = h.get("evidence") or {}
            if ((ev.get("rules") or {}).get("first_shots") or 0) < MIN_FIRST_SHOTS:
                continue
            if (v := session(ev)["moving_first_shots_pct"]) is not None:
                return v
    return None


def _next(moving: float) -> int:
    return max(FLOOR, round(moving) - STEP)


def mark(maps: list[dict], before: float | None, local: bool) -> None:
    """Each map's "target" and "step_kept" (the module doc), in place."""
    t = min(CAP, _next(before)) if before is not None else CAP
    for m in maps:
        mv = m.get("moving_pct")
        judged = (not local and mv is not None and (m.get("first_shots") or 0) >= MIN_SHOTS
                  and m.get("min", 0) * 60 >= JUDGE_S and not dmnokill.none(m))
        m["target"], m["step_kept"] = t, round(mv) <= t if judged else None
        if judged:
            t = _next(mv)


def live(rules: dict) -> str | None:
    """The strip's line for the map he is on (judge's last map), None: not under "tap"."""
    maps = rules.get("maps") or []
    if rules.get("rule") != "tap" or not maps or "target" not in maps[-1]:
        return None
    m, n = maps[-1], 1 + sum(x.get("min", 0) * 60 >= JUDGE_S for x in maps[:-1])
    mv = m.get("moving_pct")
    now = f" · now {mv:.0f} %" if mv is not None and (m.get("first_shots") or 0) >= RUN_N else ""
    return f"Map {n} target: ≤ {m['target']} % moving{now}"


def line(rules: dict) -> str:
    """The review line's part: the maps whose step was judged, kept of them and their targets."""
    maps = [m for m in rules.get("maps") or [] if m.get("step_kept") is not None]
    if not maps:
        return ""
    kept = sum(m["step_kept"] for m in maps)
    return f"; steps kept {kept}/{len(maps)}: ≤ " + "/".join(str(m["target"]) for m in maps) + " %"
