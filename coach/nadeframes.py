"""The lineups drill's review frames: his crosshair at the release and the landing at the burst
(review 1797595598: 3 of its 12 spread frames showed a knife, the grenade camera and the menu,
and none his crosshair at the release of a missed first throw).

events() gives coach.reviewframes moments from the plugin's rows (NadeDrill, coach.nadedrill):
  release  RELEASE_LEAD_S before the row's release_t: his crosshair as he lets go
  burst    BURST_AFTER_S after the row's t (the burst): the camera over the landing ring
Throws first: his missed first throws, then the first landed throw with the marks shown on each
spot; a throw's frames stay together, at most FRAMES, the missed ones spread over the session if
they do not all fit. A row from before release_t (2026-12-18) gets its burst frame only, a stuck
row (no throw, no burst) none. Each frame's "at" names the spot, the try and the row's why.
"""
from __future__ import annotations

from coach.nadereview import MISSED
from coach.reviewframes import FRAMES

RELEASE_LEAD_S = 0.1   # his crosshair just before he lets go
BURST_AFTER_S = 0.5    # the camera over the landing (CamLand runs right after the row)
MARKS = ("hints", "learn", "fade")   # views that draw the lineup's marks


def _num(x: object) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _moments(r: dict, n: int) -> list[dict]:
    """A throw's frames: its release and its burst (as far as the row has them)."""
    off = f" {r['dist']:.0f} u off" if _num(r.get("dist")) else ""
    what = (f"spot {r['spot']} ({r.get('label')}), try {n} ({r.get('view')}): {r.get('result')}{off}"
            + (f", {r['why']}" if r.get("why") else ""))
    out = []
    if _num(r.get("release_t")):
        out.append({"u": float(r["release_t"]), "lead": RELEASE_LEAD_S, "tier": 0,
                    "at": f"his crosshair {RELEASE_LEAD_S} s before the release, {what}"})
    if r.get("land") is not None and _num(r.get("t")):
        out.append({"u": float(r["t"]), "lead": -BURST_AFTER_S, "tier": 0, "at": f"the landing view after the burst, {what}"})
    return out


def _fit(throws: list[list[dict]], room: int) -> list[list[dict]]:
    """As many throws as fit in `room` frames, spread evenly over them if not all do."""
    for k in range(len(throws), 0, -1):
        got = [throws[int((j + 0.5) * len(throws) / k)] for j in range(k)]
        if sum(map(len, got)) <= room:
            return got
    return []


def events(rows: list[dict], n: int = FRAMES) -> list[dict]:
    """The moments of the nade rows worth a frame (see the module), at most n."""
    tries: dict = {}
    missed, landed = [], []
    for r in rows:
        if not isinstance(r, dict) or "spot" not in r or "result" not in r:
            continue
        k = tries[r["spot"]] = tries.get(r["spot"], 0) + 1
        ms = _moments(r, k)
        if ms and r.get("first") and r["result"] in MISSED:
            missed.append(ms)
        elif ms and r.get("landed") and r.get("view") in MARKS and r["spot"] not in [s for s, _ in landed]:
            landed.append((r["spot"], ms))
    got = _fit(missed, n)
    got += _fit([ms for _, ms in landed], n - sum(map(len, got)))
    return [m for ms in got for m in ms]
