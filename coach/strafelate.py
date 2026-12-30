"""Strafe drill: a late counter is LATE, not RELEASED (idea 1797772856-1, plugins/StrafeDrill/StrafeDrill.Late.cs).

Review 1797772856: on his released reps the median time from his last tap of the other key to the shot was 300 ms,
5 shots came 156 to 209 ms after it, and the HUD said "RELEASED", which told him he didn't tap when he did. The
plugin now names a stop whose tap (the other key down while fast) came more than COUNTER_MS but at most LATE_MS
before the shot "late": the HUD's one sentence says "LATE 190 ms" where it said "RELEASED", and the row has
"late_ms" (tap to shot). A true release (no tap, or one longer ago) stays "release".
The gate is not loosened: a late stop is still no counter, and the gate's release and release_pct count it
(released()); score() adds "late", "late_pct" (their share of the judged reps, a part of release_pct) and
"late_ms" (median tap to shot). coach.inputs.analyze_log counts the key log's late taps the same way (late_pct).
"""
from __future__ import annotations

import statistics

COUNTER_MS = 150  # StrafeDrill's CounterS: a tap this recent before the shot is a counter-strafe
LATE_MS = 500     # StrafeDrill.Late.cs's LateS: a tap at most this long before the shot is late, not released
WORD = "LATE"


def late(tap_to_shot_ms: float | None) -> bool:
    """A tap this long before the shot: late (over COUNTER_MS, at most LATE_MS)."""
    return tap_to_shot_ms is not None and COUNTER_MS < tap_to_shot_ms <= LATE_MS


def released(r: dict) -> bool:
    """A rep row stopped by letting go, a late tap too (the gate's release), its first shot stopped."""
    return r.get("stop") in ("release", "late") and r.get("moving") is False


def score(reps: list[dict], base: dict) -> dict:
    """"late", "late_pct" and "late_ms" over strafedrill.score's judged reps (`base`: its score, None
    as its release_pct while too few reps)."""
    judged = [r for r in reps if "stop" in r and (r.get("moving") is not None or r["result"] == "parked")]
    rs = [r for r in judged if r["stop"] == "late" and r.get("moving") is False]
    ms = [r["late_ms"] for r in rs if isinstance(r.get("late_ms"), (int, float))]
    return {"late": len(rs), "late_pct": round(100 * len(rs) / len(judged), 1) if base.get("release_pct") is not None else None,
            "late_ms": statistics.median(ms) if ms else None}


def told(r: dict) -> bool:
    """A late stop's row: its tap COUNTER_MS to LATE_MS before the shot, logged as late_ms, and shown "LATE <ms> ms"
    (an unfinished rep shows "FINISH <hp>" instead: coach.strafefollow; a sprayed one "SPRAYED 5": coach.strafespray)."""
    return late(r.get("late_ms")) and r.get("late_ms") == r.get("tap_ms") and (r.get("fast") or  # "FAST 3/10": coach.strafelevel
        r.get("result") in ("unfinished", "sprayed") or str(r.get("hud_result")) == f"{WORD} {r['late_ms']:.0f} ms")


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: every release whose tap came COUNTER_MS to LATE_MS before the shot was told late, every late
    stop is told(), and at least one late stop was played and shown LATE (the staged one, StrafeDrill.LateTest.cs:
    with none the check passed on nothing, e2e 1797945793)."""
    stopped = [r for r in reps if r.get("moving") is False]
    lates = [r for r in stopped if r.get("stop") == "late"]
    return [("a tap 150 to 500 ms before the shot was told LATE, not RELEASED (late_ms logged, the gate still a release)",
             not any(r.get("stop") == "release" and late(r.get("tap_ms")) for r in stopped) and all(map(told, lates))
             and any(told(r) and r.get("result") != "unfinished" for r in lates))]
