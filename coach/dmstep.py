"""Rule deathmatch under "tap": a moving target per map that steps down (review 1797531901: the
15 % limit is a cliff from where he is, 26 to 41 % moving first shots all day, and the live warning
at 15 % fired all session without effect). The session's check stays at 15 % (dmdrill.MOVING_MAX);
each map gets a reachable target of its own to beat:

  map 1        the median moving first shots of his last LAST_N DM sessions - STEP, of those
               before this one that measured them (coach.dmrule.session) over at least
               MIN_FIRST_SHOTS first shots (review 1798637763: a partial's 27 moved nothing),
               of the one or two there are with fewer, CAP with none. Review 1798641538: the
               last one alone, 4.5 minutes at 14.3 % after sessions at 34 %, set the 15 % gate
  each next    the map before's moving share - STEP (a map that judged nothing passes its
               target on)
  either way   never over CAP (review 1798639088: after a 39 % map the next target was 34 %, his
               normal level, so a bad map made a kept step easier) and never under FLOOR, the
               session's 15 %: no step goes past the gate

mark(): each map of rules["maps"] gets "target" (whole %) and "step_kept": its moving share at or
under the target as the strip rounds it; None (not judged) under JUDGE_S live, under MIN_SHOTS
first shots, with no kill on it (coach.dmnokill), or with an offline game in the session.
coach.dmrule.counter_hard counts these maps in a row instead of whole sessions.
A step is kept only if the map's rest after its first 5 minutes (coach.dmmaps "halves") is at or
under the target too, judged with MIN_SHOTS first shots in it (review 1798638284: a map passed on
its start and was not held). The next target still steps from the whole map.
console(): once a map is over, both parts of it on his console.
live(): the strip line on the map from his first spawn, "Map 2 target: ≤ 25 % moving · now 31 %"
("now" from the map's RUN_N-th first shot, as the session's running share).
line(): the review line's "; steps kept 2/4: ≤ 25/26/21/16 %", then each map's two parts.
"""
from __future__ import annotations

from coach import dmconsole, dmnokill
from coach.dmmaps import JUDGE_S
from coach.dmrule import MIN_FIRST_SHOTS, session
from coach.dmrun import RUN_N
from coach.report import TARGETS

CAP = 25                      # % moving: every map's target at most
STEP = 5                      # % under the map before's (or the last sessions') moving share
FLOOR = round(TARGETS["moving_first_shots_pct"][0])  # the session's limit: the lowest target
MIN_SHOTS = 20                # first shots on a map: fewer, its step is not judged
LAST_N = 3                    # DM sessions whose median moving share sets map 1's target


def _measured(a: dict, h: dict) -> float | None:
    """h's moving first shots if it is a DM session before a over at least MIN_FIRST_SHOTS."""
    if h.get("drill") != "dm" or h.get("started", 0) >= a.get("started", 0):
        return None
    ev = h.get("evidence") or {}
    enough = ((ev.get("rules") or {}).get("first_shots") or 0) >= MIN_FIRST_SHOTS
    return session(ev)["moving_first_shots_pct"] if enough else None


def last(a: dict, past: list[dict]) -> float | None:
    """The median of the last LAST_N sessions _measured before this one (any end), None: none."""
    v = sorted([x for h in reversed(past) if (x := _measured(a, h)) is not None][:LAST_N])
    return (v[(len(v) - 1) // 2] + v[len(v) // 2]) / 2 if v else None


def _next(moving: float) -> int:
    return max(FLOOR, min(CAP, round(moving) - STEP))


def _rest(m: dict) -> dict | None:
    """The map after its first 5 minutes, if it has enough first shots to judge."""
    h = m.get("halves")
    return h[1] if h and h[1]["first_shots"] >= MIN_SHOTS else None


def mark(maps: list[dict], before: float | None, local: bool) -> None:
    """Each map's "target" and "step_kept" (the module doc), in place."""
    t = _next(before) if before is not None else CAP
    for m in maps:
        mv = m.get("moving_pct")
        judged = (not local and mv is not None and (m.get("first_shots") or 0) >= MIN_SHOTS
                  and m.get("min", 0) * 60 >= JUDGE_S and not dmnokill.none(m))
        rest = _rest(m)
        held = judged and round(mv) <= t and (not rest or round(rest["moving_pct"]) <= t)
        m["target"], m["step_kept"] = t, held if judged else None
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


def _halves(maps: list[dict]) -> list[tuple[int, dict, str]]:
    """(number as on the strip, map, "counter 52 % then 19 %, moving …") of each map whose rest
    has enough first shots to judge."""
    out = []
    for n, m in enumerate((x for x in maps if x.get("min", 0) * 60 >= JUDGE_S), 1):
        if _rest(m):
            h = m["halves"]
            def two(key: str, h: list[dict] = h) -> str:
                return " then ".join("-" if p[key] is None else f"{p[key]:.0f} %" for p in h)
            out.append((n, m, f"counter {two('counter_of_moving_stops_pct')}, moving {two('moving_pct')}"))
    return out


def console(a: dict, ev: dict) -> None:
    """Each finished map's two parts on his console (coach.dmconsole), once. The map he is on
    is finished when he is in CS2's menu, or the session has its minutes."""
    maps = (ev.get("rules") or {}).get("maps") or []
    for n, m, both in _halves(maps if ev.get("menu") or ev.get("verified") else maps[:-1]):
        step = ""
        if m.get("step_kept") is not None:
            step = f" · step ≤ {m['target']} % {'kept' if m['step_kept'] else 'missed'}"
        dmconsole.once(a, f"Map {n}, first 5 min then the rest: {both}{step}")


def line(rules: dict) -> str:
    """The review line's part: the maps whose step was judged, kept of them, their targets, and
    both parts of each of them that has two."""
    maps = rules.get("maps") or []
    judged = [m for m in maps if m.get("step_kept") is not None]
    if not judged:
        return ""
    kept = sum(m["step_kept"] for m in judged)
    out = f"; steps kept {kept}/{len(judged)}: ≤ " + "/".join(str(m["target"]) for m in judged) + " %"
    if parts := [f"map {n} {both}" for n, m, both in _halves(maps) if m.get("step_kept") is not None]:
        out += "; by half of a map (first 5 min, then the rest): " + ", ".join(parts)
    return out
