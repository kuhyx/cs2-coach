"""Where his idle shots fell, by the plugin's phase (idea 1797684198-4; review 1797684198: 293 key-log
shots between reps against 198 in reps, though every row had "idle_fired" 0).

coach.serverplay.live counts his mouse1 presses outside the reps' windows as "idle_shots". Without the
phase that number said nothing: a pause (the clip 0 rule not holding), the away wait, his death screen or
the loading all looked alike. PeekReplay.Phases.cs appends {"t", "session", "phase"} to phases.jsonl each
time the drill's phase changes (rep, pause, wait, dead, idle, done, none); judge() gives each idle press the
phase in force at its time, in the session's evidence:
  "idle_by"    {"pause", "wait", "dead", "loading"} (+ "rep": a press in a rep's phase but outside its window);
               "loading" = before the first rep, after the end, or with no player on the server
  "idle_line"  the report line: "idle shots 293: pause 120, wait 90, dead 50, loading 33; plugin counted
               200 presses, 0 fired"
  "idle_flag"  only when the pause or the wait took over FLAG presses: the plugin build may not hold the clip 0
               rule (DrillCore/Safety.cs). A press on an empty gun is still a key-log press, so the line
               says what the rows saw ("idle" presses the plugin counted, "idle_fired" shots that went off).
An older plugin build writes no phases.jsonl: no split. Evidence only, nothing in game (HUD budget).
"""
from __future__ import annotations

import bisect
import json
from pathlib import Path

from coach.serverplay import windows

FLAG = 20
SPLIT = ("pause", "wait", "dead", "loading")


def phases(path: Path, sid: str) -> list[tuple[float, str]]:
    """Session `sid`'s phase changes in time order, from the plugin's phases.jsonl ([] if none)."""
    try:
        lines = path.read_text().splitlines()
    except OSError:
        return []
    out = []
    for ln in lines:
        try:
            r = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if isinstance(r, dict) and r.get("session") == sid and isinstance(r.get("t"), (int, float)) and isinstance(r.get("phase"), str):
            out.append((float(r["t"]), r["phase"]))
    return sorted(out)


def split(idle: list[float], ph: list[tuple[float, str]]) -> dict[str, int]:
    """Each idle press' time to the phase in force then: pause, wait and dead as they are, a rep's own
    phase "rep", everything else (before the first change, idle, done, none) "loading"."""
    by = dict.fromkeys(SPLIT, 0)
    times = [t for t, _ in ph]
    for t in idle:
        i = bisect.bisect_right(times, t)
        p = ph[i - 1][1] if i else "none"
        key = p if p in ("pause", "wait", "dead", "rep") else "loading"
        by[key] = by.get(key, 0) + 1
    return by


def _sum(rs: list[dict], key: str) -> int:
    return sum(int(r.get(key) or 0) for r in rs if "result" in r)


def line(by: dict[str, int], rs: list[dict]) -> str:
    """The report line, with what the plugin's own rows saw (their "idle" presses and "idle_fired" shots)."""
    return (f"idle shots {sum(by.values())}: " + ", ".join(f"{k} {n}" for k, n in by.items() if n or k in SPLIT)
            + f"; plugin counted {_sum(rs, 'idle')} presses, {_sum(rs, 'idle_fired')} fired")


def judge(ev: dict, rs: list[dict], clicks: list[tuple[float, str, str]], folder: Path, sid: str) -> None:
    """coach.serverdrills.evidence, in place, for a drill whose plugin logs phases (peeks): "idle_by",
    "idle_line" and, over FLAG in the pause or the wait, "idle_flag". Nothing without a timeline."""
    if not (ph := phases(folder / "phases.jsonl", sid)):
        return
    reps = windows(rs)
    idle = [t for t, kind, code in clicks if kind == "b+" and code == "1" and not any(a <= t <= b for a, b in reps)]
    ev["idle_by"] = by = split(idle, ph)
    ev["idle_line"] = line(by, rs)
    if by["pause"] > FLAG or by["wait"] > FLAG:
        fired = _sum(rs, "idle_fired")
        ev["idle_flag"] = (f"clip 0 not applied: {fired} shots went off between reps" if fired else
                           f"clip 0 not applied? pause {by['pause']}, wait {by['wait']} presses, none went off (dry clicks)")


def facts(h: list[dict]) -> list[str]:
    """coach.review: the latest session's split, and its flag."""
    evs = [e for x in h if (e := x.get("evidence") or {}).get("idle_line")]
    ev = evs[-1] if evs else {}
    return [s for s in (ev.get("idle_line"), ev.get("idle_flag") and f"plugin build: {ev['idle_flag']}") if s]
