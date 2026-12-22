"""A landing graded against where the lineup really lands (NadeDrill Centre.cs, review 1797862708:
"T Default Molotov From Long (jumpthrow)" landed 9 of 9 EDGE, 99.8 to 100.9 u off around
[1030, 2385, 126] with his aim 0 to 0.6° from the book, "T A Car Molotov" 9 of 9 EDGE at 112 u: the
book's target is not where those lineups burst). Builds on idea 1797758181-2 (centred or edge,
coach.nadeedge) and idea 1797769308-3 (the box from the centred landings, coach.nadebox).

LANDED and MISSED still go by the book's ring. When MIN or more of the session's earlier landings of
a lineup, each released within AIM_DEG of the angles (hypot of the row's dpitch, dyaw) and each an
edge one against the book, burst together (the land with the most others under the centred
threshold of it, itself counted, the earliest on a tie), their mean is its own centre, the row's
"centre" (null: none), and "centre_dist" its burst from it: a landing under the threshold of it is
"centred" too (coach.nadeedge.expected), and the retests, edge_out and the box go by that grade. In a
self-test only the TEST copy (Spot.CentreTest, stage()) is graded so.
"""
from __future__ import annotations

import math

from coach import gamelog, nadeedge, nadeselfflash

MIN, AIM_DEG = 3, 0.5   # the plugin's Centre.Min, Centre.AimDeg
TEST = " (own centre)"  # the self-test's copy
TOL = 0.2               # units: the plugin grades its unrounded burst


def _thr(nade: str) -> float:
    return min(nadeedge.SHARE * gamelog.LAND_R[nade], nadeedge.CAP_U)


def centre(lands: list[list[float]], thr: float) -> list[float] | None:
    """Centre.Of over `lands` (already the edge ones): the mean of the biggest group, None under MIN."""
    groups = [[m for m in lands if math.dist(l, m) < thr] for l in lands]
    best = max(groups, key=len, default=[])
    return [sum(x[i] for x in best) / len(best) for i in range(3)] if len(best) >= MIN else None


def _on_book(r: dict) -> bool:
    a = nadeedge._aim(r)
    return a is not None and math.hypot(*a) <= AIM_DEG + 1e-9


def expected(rows: list[dict], test: bool = True) -> list[tuple[list[float] | None, float | None]]:
    """Per row (in order): its ("centre", "centre_dist") as the plugin logs them, rounded to 0.1 u;
    `test`: a self-test's rows, only the TEST copy is graded by its centre."""
    seen: dict[tuple, list] = {}
    out = []
    for r in rows:
        key, nade = (r.get("session"), r.get("label")), r.get("nade", "smokegrenade")
        thr, land = _thr(nade), r.get("land")
        on = not test or str(r.get("label")).endswith(TEST)
        c = centre(seen.get(key, []), thr) if on else None
        out.append((None if c is None else [round(x, 1) for x in c],
                    None if c is None or not land else round(math.dist(land, c), 1)))
        if r.get("rush") is not True and r.get("result") == "landed" and land and _on_book(r) \
                and isinstance(r.get("dist"), (int, float)) and r["dist"] >= thr:
            seen.setdefault(key, []).append(land)
    return out


def stage(spots: list[dict]) -> list[dict]:
    """TEST: the map's Car Bottom flash thrown straight up at "aim" (as coach.nadeedgehelp's, it bursts
    about 178 u off, an edge landing of its 250 u ring, the bot's throws exact); none without one."""
    s = next((s for s in spots if s["nade"] == "flashbang" and nadeselfflash.SPOT in s["label"]), None)
    return [{**s, "label": s["label"] + TEST, "stage": "aim", "ang": [nadeselfflash.PITCH, s["ang"][1]],
             "centre_test": True}] if s else []


def _near(a: list | float | None, b: list | float | None) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return math.dist(*([a, b] if isinstance(a, list) else [[a], [b]])) <= TOL


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's reps (those with "landed"), in order."""
    want = expected(rows)
    logged = [(r, w) for r, w in zip(rows, want) if "centre" in r]
    staged = [r for r in rows if str(r.get("label")).endswith(TEST)]
    own = [r for r in staged if r.get("landed") and r.get("centre") and r.get("grade") == "centred"
           and (r.get("dist") or 0) >= _thr(r.get("nade", "flashbang"))]
    return [(f"a lineup whose {MIN} exact landings burst together off the book's centre graded the next ones by "
             "that spot: centred, its \"centre\" and \"centre_dist\" logged",
             bool(own)),
            ("every row logged its own centre as the mirror finds it, none outside the staged copy",
             bool(logged) and all(_near(r["centre"], c) and _near(r.get("centre_dist"), d) for r, (c, d) in logged)
             and all(r.get("centre") is None for r in rows if not str(r.get("label")).endswith(TEST)))]
