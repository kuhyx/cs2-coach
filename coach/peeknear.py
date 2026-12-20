"""Near-miss stop feedback on a lost pistol rep (plugins/PeekReplay/NearMiss.cs, PeekReplay.Near.cs), [1797710335-2].

Review 1797710335: up close on Underpass he lost 0-hit sprays at 41-58 u/s after releases of 52-102 ms, under the
CZ's 81.6 limit, so he was never told he was still slowing down. Ports StrafeDrill's near-miss feedback (idea
1797518682-2). Every rep row logs "release_speed_ratio" (his speed at the first shot over the gun's limit, 2
decimals; null: no shot) and "letgo_ms" (ms from letting go of all of W/A/S/D to the first shot; null: a key
still held at it, never held in the rep, or no shot). A "lost" or "spray_miss" rep with a pistol whose first shot
came with no key held at SHOW_RATIO of the limit or more says it in its headline in place of the bare "LOST" /
"BURST 2-3, then reset": "LOST: 58 u/s, 52 ms after letting go: wait for the stop" ("NO HIT: ..." on a
spray_miss). HUD budget: no new line (the stop line that said the same is dropped). Priority in the plugin's
Told: after the no-shot headline, before the height bias (coach.peekbias).

score() adds near_stop_n / near_stop_pct: the lost or spray_miss pistol reps with a shot, and the share of them
that were near misses (release over half the limit), which the coach can flag. checks() is the e2e's.
"""
from __future__ import annotations

from coach.peekpistol import PISTOLS

SHOW_RATIO = 0.5  # NearMiss.ShowRatio
LOSSES = ("lost", "spray_miss")
LOGGED = ("every rep with a shot logs release_speed_ratio = speed / limit and letgo_ms (null or 0+), "
          "a rep with no shot logs neither")


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def is_near(r: dict) -> bool:
    """A lost or spray_miss pistol rep whose first shot came after letting go, at half the limit or more."""
    return (r.get("result") in LOSSES and r.get("weapon") in PISTOLS and _num(r.get("release_speed_ratio"))
            and r["release_speed_ratio"] >= SHOW_RATIO and _num(r.get("letgo_ms")))


def told(r: dict) -> str | None:
    """The headline of a near miss (NearTold), None: the rep's own words."""
    if not is_near(r):
        return None
    return f"{'LOST' if r['result'] == 'lost' else 'NO HIT'}: {r['speed']:.0f} u/s, {r['letgo_ms']:.0f} ms after letting go: wait for the stop"


def score(rs: list[dict], wins: list[tuple[float, float]] | None = None, slack: float = 5.0) -> dict:
    """near_stop_n (near misses) and near_stop_pct (of the lost or spray_miss pistol reps with a shot)."""
    reps = [r for r in rs if r.get("result") in LOSSES and r.get("weapon") in PISTOLS and _num(r.get("release_speed_ratio"))
            and (wins is None or any(a - slack <= r.get("t", 0) <= b + slack for a, b in wins))]
    n = sum(map(is_near, reps))
    return {"near_stop_n": n, "near_stop_pct": round(100 * n / len(reps), 1) if reps else None}


def _row(r: dict) -> bool:
    ratio, ms, speed, limit = r.get("release_speed_ratio"), r.get("letgo_ms"), r.get("speed"), r.get("limit")
    if not (r.get("shots") or 0) or not _num(speed):
        return ratio is None and ms is None
    return (_num(ratio) and _num(limit) and limit > 0 and abs(ratio - speed / limit) <= 0.011
            and (ms is None or _num(ms) and ms >= 0))


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The e2e's: the fields on every rep (a rep with a shot logs a speed, FirstStop)."""
    return [(LOGGED, bool(reps) and any(_num(r.get("release_speed_ratio")) for r in reps) and all(map(_row, reps)))]
