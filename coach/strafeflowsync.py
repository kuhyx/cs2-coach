"""Counter-strafe flow: scoring that separates the faults (review 1797522918; plugins/StrafeFlow/
StrafeFlow.Sync.cs).

One clean_pct mixed out-of-sync stops, release stops and real overshoots, so his 0 % said nothing
about what to fix. A stop is in sync when he was at speed as it began: cue_speed (his speed at STOP,
at his own pace at his tap) >= AT_SPEED x the AK's run speed. score() adds faults():

    "synced", "sync_pct": stops in sync, of all judged stops
    among the synced stops: "tap_pct" (clean on the 0.15 s standard: the drill metric),
    "release_pct" (slow or let_go: he let go rather than tapped), "late_tap_pct" (late_tap: he
    let go, slowed under AT_SPEED x TOP, and only then tapped; review 1797611987), "overshoot_pct", and
    "sync_decel_ms" (the median decel_ms, his counter press to under the limit), and "sides" (the
    same per run side, A and D apart: coach.strafeflowside; review 1797611987)

The session is SESSION_STOPS synced stops (the plugin counts them, each stop row's "in_sync" and
"synced"); the gate takes tap_pct >= 80 % over them, and a session under SYNC_MIN_PCT % in sync is
not valid (gate()). A row from before says no "in_sync": its cue_speed decides.
"""
from __future__ import annotations

from collections.abc import Callable

from coach.analyze import MAX_SPEED
from coach.strafeflowself import AT_SPEED
from coach.strafeflowside import sides, wrong_side
from coach.xhairscore import median

TOP = MAX_SPEED["ak47"]   # the AK only (coach.strafeflowweapon)
SYNC_MIN_PCT = 50         # under this % of stops in sync: the session is not valid


def synced(r: dict) -> bool:
    """A stop he was at speed for: the plugin's word, else from its cue_speed."""
    if isinstance(r.get("in_sync"), bool):
        return r["in_sync"]
    v = r.get("cue_speed")
    return isinstance(v, (int, float)) and v >= AT_SPEED * TOP


def faults(stops: list[dict], clean: Callable[[dict], bool], ended: bool, least: int) -> dict:
    """The stops in sync and, among them, the taps (`clean`), releases and overshoots apart; their
    percents only over `least` synced stops or once the session `ended` (else None, as clean_pct)."""
    sync = [r for r in stops if synced(r)]
    n = len(sync)
    enough = n >= least or ended

    def pct(k: int) -> float | None:
        return round(100 * k / n, 1) if n and enough else None
    return {"synced": n, "sync_pct": round(100 * n / len(stops), 1) if stops else None,
            "tap_pct": pct(sum(clean(r) for r in sync)),
            "release_pct": pct(sum(r["result"] in ("slow", "let_go") and not clean(r) for r in sync)),
            "late_tap_pct": pct(sum(r["result"] == "late_tap" for r in sync)),
            "overshoot_pct": pct(sum(r["result"] == "overshoot" for r in sync)),
            "sides": sides(sync, clean, enough, stops), "wrong_side": wrong_side(stops),
            "sync_decel_ms": median([r["decel_ms"] for r in sync if isinstance(r.get("decel_ms"), (int, float))])}


def gate(g: dict, stops: int) -> str | None:
    """Why the session can't count: under SYNC_MIN_PCT % of its stops in sync, or fewer than `stops`
    synced stops (a complete session has its session's). None: it counts."""
    if g["sync_pct"] is not None and g["sync_pct"] < SYNC_MIN_PCT:
        return f"out of sync: {g['synced']} of {g['stops']} stops at speed ({g['sync_pct']} %, under {SYNC_MIN_PCT} %)"
    if g["complete"] or g["synced"] >= stops:
        return None
    return f"{g['synced']} of {stops} stops in sync"


def test_checks(rs: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's bot runs at speed every time: each stop in sync, the plugin's count with it."""
    own = [r for r in rs if r.get("result") in ("clean", "slow", "let_go", "overshoot", "late", "early", "late_tap")]
    return [("every stop from a run at speed was in sync, counted toward the session",
             bool(own) and all(r.get("in_sync") is True and synced({"cue_speed": r.get("cue_speed")}) for r in own)
             and sorted(r.get("synced") or 0 for r in own) == list(range(1, len(own) + 1)))]
