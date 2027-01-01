"""Rule deathmatch under "tap": a moving target per map that steps down (review 1797531901: the
15 % limit is a cliff from where he is, 26 to 41 % moving first shots all day, and the live warning
at 15 % fired all session without effect). The session's check stays at 15 % (dmdrill.MOVING_MAX);
each map gets a reachable target of its own to beat, one ladder per side, T with the AK and CT with
the M4A1-S (coach.dmside), as his M4 maps have more moving shots than his AK maps (review
1798462069: 18 % on a 3-minute AK map set the next, an M4 map, to 15 %, and he ended it at 42 %):

  a side's first map in the session   the median moving first shots of his last LAST_N maps on that
               side before the session - STEP, of those that judge a step (_judged: MIN_SHOTS first
               shots or more), of the one or two there are with fewer, CAP with none. The median,
               as one short good map alone would set the gate (review 1798641538)
  its next ones   the moving share of the map before on that side - STEP (a map that judged
               nothing passes its target on); a map never moves the other side's target
  either way   never over CAP (review 1798639088: after a 39 % map the next target was 34 %, his
               normal level, so a bad map made a kept step easier) and never under FLOOR, the
               session's 15 %: no step goes past the gate

mark(): each map of rules["maps"] gets "target" (whole %) and "step_kept": its moving share at or
under the target as the strip rounds it; None (not judged) under JUDGE_S live, under MIN_SHOTS
first shots, with no kill on it (coach.dmnokill), or with an offline game in the session. A map
whose side nothing tells steps on a ladder of such maps.
coach.dmrule.counter_hard counts these maps in a row instead of whole sessions.
A step on a map past 5 minutes is kept only if its second part (coach.dmmaps "halves") is at or
under the target too, judged with MIN_SHOTS first shots in it (review 1798638284: a map passed on
its start and was not held). A shorter map's halves are only reported. The next target still steps
from the whole map.
console(): once a map is over, its rifle's headshots (coach.dmhs.said) and both halves of it
(coach.dmlives.text) on his console.
live(): the strip line on the map from his first spawn, "Map 2 target: ≤ 25 % moving · now 31 %"
("now" from the map's RUN_N-th first shot, as the session's running share).
line(): the review line's "; steps kept AK 1/1 (≤ 18 %), M4A1-S 0/2 (≤ 25/21 %)", per rifle (the
halves are coach.dmmaps.line's).
recent(): rules["moving_last3"], each side's rifle and the median moving share of its last LAST_N
_judged maps, this session's included: "Moving, last 3 maps: AK 14 %, M4A1-S 31 %", in the review
line and on his console once the session has its minutes. A session reports only the rifle it was
played with, so the gap between the two stayed hidden (idea 1798833806-3: M4A1-S 31, 34, 31 % on
its last three full maps, AK 14, 14 on its last two).
"""
from __future__ import annotations

import statistics

from coach import dmconsole, dmlives, dmnokill
from coach.dmhs import said as hs_said
from coach.dmmaps import HALF_S, JUDGE_S
from coach.dmoffgun import NAMES
from coach.dmrun import RUN_N
from coach.dmside import DEFAULT
from coach.report import TARGETS

CAP = 25                      # % moving: every map's target at most
STEP = 5                      # % under the moving share of the map before (or his last maps) on that side
FLOOR = round(TARGETS["moving_first_shots_pct"][0])  # the session's limit: the lowest target
MIN_SHOTS = 20                # first shots on a map: fewer, its step is not judged
LAST_N = 3                    # maps on a side whose median moving share sets its first target, and is said


def _judged(m: dict) -> bool:
    """Long enough, with enough first shots and a kill: its moving share says something."""
    return (m.get("moving_pct") is not None and (m.get("first_shots") or 0) >= MIN_SHOTS
            and m.get("min", 0) * 60 >= JUDGE_S and not dmnokill.none(m))


def _before(a: dict, past: list[dict], side: str | None) -> list[dict]:
    """His _judged maps on this side before this session, the oldest first."""
    maps = [m for h in past if h.get("drill") == "dm" and h.get("started", 0) < a.get("started", 0)
            for m in ((h.get("evidence") or {}).get("rules") or {}).get("maps") or []]
    return [m for m in maps if m.get("side") == side and _judged(m)
            and m.get("step_kept", False) is not None]  # None: an offline game


def last(a: dict, past: list[dict], side: str | None) -> float | None:
    """The median of his last LAST_N _judged maps on this side before this session, None: none."""
    v = [m["moving_pct"] for m in _before(a, past, side)]
    return statistics.median(v[-LAST_N:]) if v else None


def recent(a: dict, past: list[dict], maps: list[dict], local: bool) -> dict:
    """{"moving_last3": {rifle: median %}}, T's first (the module doc); a side never judged: left out."""
    out = {}
    for side in ("T", "CT"):
        here = [m for m in maps if m.get("side") == side and _judged(m) and not local]
        if v := (_before(a, past, side) + here)[-LAST_N:]:
            gun = v[-1].get("gun") or DEFAULT[side]
            out[NAMES.get(gun, gun.removeprefix("weapon_"))] = statistics.median(m["moving_pct"] for m in v)
    return {"moving_last3": out}


def said(rules: dict) -> str | None:
    """Both rifles' moving share side by side, None: none judged (or a session from before it)."""
    v = rules.get("moving_last3") or {}
    return f"Moving, last {LAST_N} maps: " + ", ".join(f"{gun} {mv:.0f} %" for gun, mv in v.items()) if v else None


def _next(moving: float) -> int:
    return max(FLOOR, min(CAP, round(moving) - STEP))


def _rest(m: dict) -> dict | None:
    """A map past 5 minutes: its second part, if it has enough first shots to judge."""
    h = m.get("halves") if m.get("min", 0) * 60 > HALF_S else None  # shorter: no gate on its halves
    return h[1] if h and h[1]["first_shots"] >= MIN_SHOTS else None


def mark(maps: list[dict], a: dict, past: list[dict], local: bool) -> None:
    """Each map's "target" and "step_kept" (the module doc), in place."""
    targets: dict[str | None, int] = {}  # by side
    for m in maps:
        if (side := m.get("side")) not in targets:
            before = last(a, past, side)
            targets[side] = _next(before) if before is not None else CAP
        t, judged = targets[side], not local and _judged(m)
        rest = _rest(m)
        held = judged and round(m["moving_pct"]) <= t and (not rest or round(rest["moving_pct"]) <= t)
        m["target"], m["step_kept"] = t, held if judged else None
        if judged:
            targets[side] = _next(m["moving_pct"])


def live(rules: dict) -> str | None:
    """The strip's line for the map he is on (judge's last map), None: not under "tap"."""
    maps = rules.get("maps") or []
    if rules.get("rule") != "tap" or not maps or "target" not in maps[-1]:
        return None
    m = maps[-1]
    mv = m.get("moving_pct")
    if mv is None or (m.get("first_shots") or 0) < RUN_N:
        return f"Moving: ≤ {m['target']} %"
    return f"Moving: {mv:.0f} % (≤ {m['target']} %)"


def console(a: dict, ev: dict) -> None:
    """Each finished map's headshots and halves on his console (coach.dmconsole), once. The map he is on
    is finished when he is in CS2's menu, or the session has its minutes. Then both rifles' share (said)."""
    maps = (ev.get("rules") or {}).get("maps") or []
    done = maps if ev.get("menu") or ev.get("verified") else maps[:-1]
    for n, m in enumerate((x for x in done if x.get("min", 0) * 60 >= JUDGE_S), 1):  # as on the strip
        if hs := hs_said(n, m, ev["rules"]):
            dmconsole.once(a, hs)
        if h := m.get("halves"):
            step = ""
            if m.get("step_kept") is not None:
                step = f" · step ≤ {m['target']} % {'kept' if m['step_kept'] else 'missed'}"
            dmconsole.once(a, f"Map {n} halves {dmlives.text(h)}{step}")
    if ev.get("verified"):  # once: every map is in
        dmconsole.once(a, said(ev.get("rules") or {}))


def line(rules: dict) -> str:
    """The review line's part, per rifle: the maps whose step was judged, kept of them and their
    targets (a session from before coach.dmside: no rifle named)."""
    by: dict[str, list[dict]] = {}
    for m in rules.get("maps") or []:
        if m.get("step_kept") is not None:
            gun = m.get("gun") or ""
            by.setdefault(NAMES.get(gun, gun.removeprefix("weapon_")), []).append(m)
    kept = [f"{gun} {sum(m['step_kept'] for m in ms)}/{len(ms)} (≤ {'/'.join(str(m['target']) for m in ms)} %)".strip()
            for gun, ms in by.items()]
    return ("; steps kept " + ", ".join(kept) if kept else "") + (f"; {both}" if (both := said(rules)) else "")
