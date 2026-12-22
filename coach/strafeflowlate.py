"""Counter-strafe flow: a late tap is timed too (review 1797861550; plugins/StrafeFlow/StrafeFlow.Late.cs).

A late tap was judged at the tap itself, so release_ms was null on all 38 of them and stop_ms only
repeated the gap: the rows could not show how much slower a 62 ms gap stops him than a 16 ms one, nor
his speed at the tap (cue_speed holds the run's peak). Now a late_tap row (still not clean, streak 0)
is written once he is under the limit and says "tap_v" (his speed at the tap, u/s) and "under_ms" (the
run key's release to under the limit; None: not under LATE_S after the tap); both are None on every
other self row, and its release_ms stays None, so the taps' release median keeps its meaning.

stats() (in score(), through coach.strafeflowgap) gives the late taps' median under_ms and tap_v, and
"under_by_gap": every self tap's release to under the limit (a late tap's under_ms, any other tap's
release_ms) by its gap in ticks, so the review can read what each tick of gap costs him.
"""
from __future__ import annotations

from coach.analyze import MAX_SPEED
from coach.strafeflowself import AT_SPEED, SELF_STOP_MS, self_paced
from coach.xhairscore import median

FIELDS = ("tap_v", "under_ms")  # the self-test's row fields for it
TICK_MS = 15.625  # a key gap comes in server ticks (64 tick)


def _int(r: dict, k: str) -> int | None:
    return v if isinstance(v := r.get(k), int) else None


def _under(r: dict) -> int | None:
    """A self tap's release to under the limit: a late tap's under_ms, any other tap's release_ms."""
    return _int(r, "under_ms" if r.get("result") == "late_tap" else "release_ms")


def by_gap(stops: list[dict]) -> list[dict]:
    """Each gap in ticks (an overlap counts as 0) with its taps, their median gap and median release to under."""
    bins: dict[int, list[tuple[int, int]]] = {}
    for r in stops:
        if self_paced(r) and (g := _int(r, "gap_ms")) is not None and (u := _under(r)) is not None:
            bins.setdefault(max(0, round(g / TICK_MS)), []).append((g, u))
    return [{"ticks": t, "n": len(p), "gap_ms": median([g for g, _ in p]), "under_ms": median([u for _, u in p])}
            for t, p in sorted(bins.items())]


def stats(stops: list[dict]) -> dict:
    """score()'s late-tap timing: the late taps' median under_ms and tap_v, and the release to under by gap."""
    late = [r for r in stops if self_paced(r) and r.get("result") == "late_tap"]
    return {"late_under_ms": median([u for r in late if (u := _int(r, "under_ms")) is not None]),
            "late_tap_v": median([v for r in late if (v := _int(r, "tap_v")) is not None]),
            "under_by_gap": by_gap(stops)}


def test_checks(own: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's late taps (its bot slows to 0.6 x top, taps, and stops dead): each says its speed
    at the tap, over the limit and under AT_SPEED x top, and its release to under, from its gap to
    SELF_STOP_MS later; no other row has either."""
    top = AT_SPEED * MAX_SPEED["ak47"]
    late = [r for r in own if r.get("result") == "late_tap"]

    def timed(r: dict) -> bool:
        v, u, g = _int(r, "tap_v"), _int(r, "under_ms"), _int(r, "gap_ms")
        return v is not None and (r.get("limit") or 0) < v < top and u is not None and g is not None and g <= u <= g + SELF_STOP_MS

    return [("late tap: its row says its speed at the tap and its release to under the limit",
             bool(late) and all(map(timed, late))
             and all(r.get("tap_v") is None and r.get("under_ms") is None for r in own if r.get("result") != "late_tap"))]
