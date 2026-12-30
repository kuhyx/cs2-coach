"""Strafe drill: a late counter is LATE, not RELEASED (idea 1797772856-1, plugins/StrafeDrill/StrafeDrill.Late.cs).

Review 1797772856: on his released reps the median time from his last tap of the other key to the shot was 300 ms,
5 shots came 156 to 209 ms after it, and the HUD said "RELEASED", which told him he didn't tap when he did. The
plugin now names a stop whose tap (the other key down while fast) came more than COUNTER_MS but at most LATE_MS
before the shot "late": the HUD's one sentence says "LATE 190 ms" where it said "RELEASED", and the row has
"late_ms" (tap to shot). A true release (no tap, or one longer ago) stays "release".
The gate is not loosened: a late stop is still no counter, and the gate's release and release_pct count it
(released()); score() adds "late", "late_pct" (their share of the judged reps, a part of release_pct) and
"late_ms" (median tap to shot). coach.inputs.analyze_log counts the key log's late taps the same way (late_pct).

A real tap (idea 1798650060-3, StrafeDrill.Released.cs): in 10 of the 45 main reps of review 1798650060 the ms shown was
his last change of direction, not his stop. The row's "real_tap" says whether the last tap came within REAL_MS of letting
go; without one the stop is no LATE and the HUD says "RELEASED 643 ms", letting go to the shot (up_ms). score() adds
"real_tap_pct" (their share of the stopped first shots that can tell) and "real_tap_ms" (their median tap to shot), and
brief() gives the session review both. Older rows are read by tap_ms and up_ms (real()); with neither, both are None.
"""
from __future__ import annotations

import statistics

from coach import strafetaps

COUNTER_MS = 150  # StrafeDrill's CounterS: a tap this recent before the shot is a counter-strafe
LATE_MS = 500     # StrafeDrill.Late.cs's LateS: a tap at most this long before the shot is late, not released
WORD = "LATE"
REAL_MS = 80      # StrafeDrill.Peek.cs's PeekCounterS: a tap this close to letting go was his stop
RELEASED = "each row says if the tap was real; without one the stop showed \"RELEASED <up_ms> ms\", never the tap's ms"
SLOW_MS = 250     # a still stop (nothing fast for HistS, 300 ms) let go later than this: over TapGraceS after he was slow


def late(tap_to_shot_ms: float | None) -> bool:
    """A tap this long before the shot: late (over COUNTER_MS, at most LATE_MS)."""
    return tap_to_shot_ms is not None and COUNTER_MS < tap_to_shot_ms <= LATE_MS


def released(r: dict) -> bool:
    """A rep row stopped by letting go, a late tap too (the gate's release), its first shot stopped."""
    return r.get("stop") in ("release", "late") and r.get("moving") is False


def real(r: dict) -> bool | None:
    """His last tap was his stop: the row's real_tap, else (older rows) by tap_ms and up_ms; None: can't tell."""
    if "real_tap" in r:
        return r["real_tap"]
    tap, up = r.get("tap_ms"), r.get("up_ms")
    if tap is None:
        return False if "tap_ms" in r and "up_ms" in r else None
    if up is None:
        return None
    return True if abs(tap - up) <= REAL_MS else None if r.get("stop") == "still" and up < SLOW_MS else False


def reals(reps: list[dict]) -> tuple[list[dict], int]:
    """The stopped first shots after a real tap, and how many stopped ones can tell."""
    known = [r for r in reps if r.get("moving") is False and real(r) is not None]
    return [r for r in known if real(r)], len(known)


def shown_released(r: dict) -> str | None:
    """The sentence of a release or still stop without a real tap (None: the usual word, up_ms unknown or a real tap)."""
    return f"RELEASED {r['up_ms']:.0f} ms" if r.get("real_tap") is False and r.get("up_ms") is not None else None


def brief(rec: dict) -> dict:
    """The session review's part for a strafe session: the share of real taps and their median tap to shot."""
    mine, n = reals(strafetaps.out(rec.get("rows") or [])) if rec.get("drill") == "strafe" else ([], 0)
    if not n:
        return {}
    ms = f", a median {statistics.median(r['tap_ms'] for r in mine):.0f} ms from tap to shot" if mine else ""
    return {"strafe_real_taps": f"real counter taps (the other key within {REAL_MS} ms of letting go): {len(mine)} of {n} "
                                f"stopped first shots ({100 * len(mine) / n:.1f} %){ms}; the rest just let go"}


def score(reps: list[dict], base: dict) -> dict:
    """"late", "late_pct" and "late_ms" over strafedrill.score's judged reps (`base`: its score, None
    as its release_pct while too few reps); "real_tap_pct" and "real_tap_ms"."""
    judged = [r for r in reps if "stop" in r and (r.get("moving") is not None or r["result"] == "parked")]
    rs = [r for r in judged if r["stop"] == "late" and r.get("moving") is False]
    mine, n = reals(reps)
    ms = [r["late_ms"] for r in rs if isinstance(r.get("late_ms"), (int, float))]
    return {"late": len(rs), "late_pct": round(100 * len(rs) / len(judged), 1) if base.get("release_pct") is not None else None,
            "late_ms": statistics.median(ms) if ms else None,
            "real_tap_pct": round(100 * len(mine) / n, 1) if n else None,
            "real_tap_ms": statistics.median(r["tap_ms"] for r in mine) if mine else None}


def told(r: dict) -> bool:
    """A late stop's row: its tap COUNTER_MS to LATE_MS before the shot, logged as late_ms, and shown "LATE <ms> ms"
    (an unfinished rep shows "FINISH <hp>" instead: coach.strafefollow; a sprayed one "SPRAYED 5": coach.strafespray)."""
    return late(r.get("late_ms")) and r.get("late_ms") == r.get("tap_ms") and (r.get("fast") or  # "FAST 3/10": coach.strafelevel
        r.get("result") in ("unfinished", "sprayed") or str(r.get("hud_result")) == f"{WORD} {r['late_ms']:.0f} ms")


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: every release whose real tap came COUNTER_MS to LATE_MS before the shot was told late, every late
    stop is told(), and at least one late stop was played and shown LATE (the staged one, StrafeDrill.LateTest.cs:
    with none the check passed on nothing, e2e 1797945793); and a stop without a real tap (the tap opening's first reps
    have none) showed shown_released(), one at least."""
    stopped = [r for r in reps if r.get("moving") is False]
    lates = [r for r in stopped if r.get("stop") == "late"]
    let_go = [r for r in stopped if r.get("stop") == "release" and r.get("result") not in ("unfinished", "sprayed")]
    return [("a real tap 150 to 500 ms before the shot was told LATE, not RELEASED (late_ms logged, the gate still a release)",
             not any(r.get("stop") == "release" and real(r) and late(r.get("tap_ms")) for r in stopped) and all(map(told, lates))
             and any(told(r) and r.get("result") != "unfinished" for r in lates)),
            (RELEASED, all("real_tap" in r for r in reps) and all(real(r) for r in lates) and any(map(shown_released, let_go))
             and all(r.get("hud_result") == (shown_released(r) or "RELEASED") for r in let_go))]
