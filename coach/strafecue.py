"""Strafe drill: a tick at the moment he can shoot (idea 1797862536-0, plugins/StrafeDrill/StrafeDrill.Cue.cs).

Review 1797862536: 12 of 13 shots came 185 ms or more after his tap. The LATE word (coach.strafelate) names a late
click after the fact; the tick trains the timing itself. Once his counter tap is registered and his speed first drops
to the limit or below (at most CounterS, 150 ms, after the tap), the plugin plays one short tick to him alone, once per tap,
with no HUD text. It plays while fewer than OFF of his last REPS judged reps were counter-strafes (under 60 %), then
it is off so he doesn't depend on it. Each rep row has "cue" (the tick on this rep) and "cue_to_shot_ms" (the last
tick to his first shot; null: no tick before it). score() adds "cue_reps" (reps with the tick on) and
"cue_to_shot_ms" (their median tick to shot).
"""
from __future__ import annotations

import statistics

from coach import strafetaps

REPS = 10  # Tally.CueReps: the last judged reps the tick looks at
OFF = 6    # Tally.CueOff: this many counter-strafes of them turn it off


def judged(r: dict) -> bool:
    """A rep the tally counts as a shot (its first shot judged, or parked); never a tap rep (coach.strafetaps)."""
    return not strafetaps.tap(r) and (r.get("moving") is not None or r.get("result") == "parked")


def counter(r: dict) -> bool:
    return r.get("stop") == "counter" and r.get("moving") is False


def on(rows: list[dict]) -> list[bool]:
    """For each rep row in order, whether the tick should be on: under OFF counters in the last REPS judged reps before it."""
    last: list[bool] = []
    out = []
    for r in rows:
        out.append(sum(last[-REPS:]) < OFF)
        if judged(r):
            last.append(counter(r))
    return out


def score(reps: list[dict]) -> dict:
    ms = [r["cue_to_shot_ms"] for r in reps if isinstance(r.get("cue_to_shot_ms"), (int, float))]
    return {"cue_reps": sum(r.get("cue") is True for r in reps), "cue_to_shot_ms": statistics.median(ms) if ms else None}


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: a tick played and was timed, every timed one after its tap (at most the tap's ms before the shot)
    on a rep with the tick on, and the tick on exactly while under OFF of the last REPS judged reps were counters."""
    rs = [r for r in reps if "result" in r]
    timed = [r for r in rs if r.get("cue_to_shot_ms") is not None]
    return [("a tick played once his tap had him under the limit, timed to the shot (cue_to_shot_ms), on while under "
             f"{OFF} of his last {REPS} reps were counter-strafes",
             bool(timed) and all(r.get("cue") is True and r.get("tap_ms") is not None and 0 <= r["cue_to_shot_ms"] <= r["tap_ms"]
                                 for r in timed)
             and [r.get("cue") for r in rs] == on(rs))]

