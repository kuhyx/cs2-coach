"""Trade drill: a session's spots near to far, by the killer's distance (plugins/TradeDrill/Model.Band.cs).

Review 1797606066: his only trade came on the closest killer (652 u); the spots at 1302 to 1584 u got 0 hits in 6
reps, yet in outcome order they came up as early as the easy ones. coach.tradedrill.session() orders a map's spots
by band of killer_dist (< 900, 900 to 1400, > 1400 u; no distance: the last band), the ones he let go in the match
("missed") first within a band, then the nearer first, and gives each spot its "band" (0 the nearest). A killer on
another level (coach.tradebusy.level: over 96 u above or below him, past 700 u; review 1797709033588) goes in the last band. The plugin
serves a band only once UNLOCK spots of the band before it (all of them, if it has fewer) are cleared or have
reached full speed (or are parked, coach.tradepark; coach.tradestage TOP, the review's "stage 2": the ladder has 2 stages since its HP stages were
left out). The farthest band served so far, "open", never closes again. Each rep row logs its spot's "band" and
the "open" band at its start; the HUD footer shows the spot's band.
"""
from __future__ import annotations

from coach import tradebusy

NEAR, FAR = 900.0, 1400.0
LABELS = ("< 900 u", "900-1400 u", "> 1400 u")
UNLOCK = 2                     # spots of a band at full speed (or cleared) that open the next
TEST_DISTS = (150.0, 1000.0, 1500.0)  # the self-test's spots, one band each (their killers all stand 150 u off)
CHECK = "the spots came near to far: a farther band only after a trade opened it, never one not open yet"


def band(dist: object) -> int:
    """The band of a killer this far off."""
    if not isinstance(dist, (int, float)):
        return len(LABELS) - 1
    return 0 if dist < NEAR else 1 if dist <= FAR else 2


def spot_band(s: dict) -> int:
    """A spot's band: by its killer's distance, the last one with the killer on another level."""
    return len(LABELS) - 1 if tradebusy.level(s) else band(s.get("killer_dist"))


def banded(spots: list[dict]) -> list[dict]:
    """The spots near to far, the missed ones first in each band, each with its "band"."""
    def key(s: dict) -> tuple:
        d = s.get("killer_dist")
        return spot_band(s), s.get("outcome") != "missed", d if isinstance(d, (int, float)) else 0.0
    return [s | {"band": spot_band(s)} for s in sorted(spots, key=key)]


def test_spots(spots: list[dict]) -> list[dict]:
    """The self-test's spots, one band each in turn, so its session plays a band's unlock."""
    return [s | {"killer_dist": TEST_DISTS[i % len(TEST_DISTS)]} for i, s in enumerate(spots)]


def bands_ok(reps: list[dict]) -> bool:
    """Every rep's band open at its start; the open band starts at the nearest served (farther if that spot began at
    full speed, coach.tradefast), rises only right after a trade or a rep that parked its spot (its next rep came back
    "parked"), never falls; and a farther band was served (the self-test opens one)."""
    rs = [r for r in reps if "result" in r]
    if not rs or not all(isinstance(r.get("band"), int) and isinstance(r.get("open"), int) for r in rs):
        return False
    def parked(i: int) -> bool:
        return next((bool(r.get("parked")) for r in rs[i + 1:] if r.get("spot") == rs[i].get("spot")), False)
    rises = all(b["open"] == a["open"] or (b["open"] > a["open"] and (a.get("traded") or parked(i)))
                for i, (a, b) in enumerate(zip(rs, rs[1:])))
    first = min(r["band"] for r in rs)
    return rises and all(r["band"] <= r["open"] for r in rs) and (rs[0]["open"] == first or "stage_from" in rs[0]) and any(
        r["band"] > first for r in rs)
