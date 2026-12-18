"""The grenade drills in the session review: the lineups drill (nades, coach.nadereview and
coach.nadeframes) and the utility drill (util). Neither fires a gun: a click there is a throw or
a knife swing, so the review reads no first shots for any drill in GRENADE and judges its throws
from the plugin's rows instead (review 1797596074 for the lineups drill; review 1797610889 for
the util drill: first_shots said 73.3 % moving out of 135, knife swings between reps and flash
throws, and 6 of its frames showed the knife).

The util drill's numbers (releases()) come from its rows' "release" (UtilityDrill Model.cs: his
speed, air and duck as he let go): still, run and air releases, the median release speed, and the
share of his flashes that self-flashed him. Its frames (events()) are each throw's release
(RELEASE_LEAD_S before a row's "release_t", once the plugin writes one) and its burst (a flash or
HE row comes SETTLE_S after its burst; a molotov's comes when its fire is out, so it has none):
wasted first throws first, then his other wasted throws, then the useful ones, a throw's frames
together, spread over the session when they do not all fit.
"""
from __future__ import annotations

import statistics

from coach import nadeframes, nadereview
from coach.nadefresh import KINDS
from coach.reviewframes import FRAMES

UTIL_NOTE = "utility drill: throws are judged in rows (release speed, air, self-flash)"
MOVING_U = 10.0   # UtilityDrill Release.MovingU (coach.nadedrill.MOVING): faster is a running throw
SETTLE_S = 0.3    # UtilityDrill SettleS: a flash's or HE's row is written this long after its burst
RELEASE_LEAD_S = nadeframes.RELEASE_LEAD_S


def _num(x: object) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _throws(rows: list) -> list[dict]:
    return [r for r in rows if isinstance(r, dict) and "spot" in r and "result" in r]


def releases(rows: list) -> dict:
    """The util session's throws by release (still, run, air), the median release speed, and
    the share of its flashes that self-flashed him."""
    rs = _throws(rows)
    rel = [r["release"] for r in rs if isinstance(r.get("release"), dict) and _num(r["release"].get("speed"))]
    air = [x for x in rel if x.get("air")]
    flashes = [r for r in rs if r.get("nade") == "flashbang"]
    return {"throws": len(rs), "releases": len(rel), "still": sum(not x.get("air") and x["speed"] <= MOVING_U for x in rel),
            "run": sum(not x.get("air") and x["speed"] > MOVING_U for x in rel), "air": len(air),
            "median_release_speed": round(statistics.median(x["speed"] for x in rel)) if rel else None,
            "useful": sum(bool(r.get("useful")) for r in rs), "flashes": len(flashes),
            "self_fail_pct": round(100 * sum(bool(r.get("self_fail")) for r in flashes) / len(flashes), 1) if flashes else None,
            "sign": f"still: on the ground at {MOVING_U:.0f} u/s or less as he let go, run: faster, air: jumping"}


def _moments(r: dict) -> list[dict]:
    """A util throw's frames: its release and its burst (as far as the row has them)."""
    rel = r.get("release") if isinstance(r.get("release"), dict) else {}
    what = (f"spot {r['spot']} ({r.get('label')}), try {r.get('try')}, {r.get('nade')}"
            + (", first" if r.get("first") else "") + f": {r.get('result')}, hit {r.get('hit')}, self {r.get('self')}"
            + (f", released at {rel['speed']:.0f} u/s" if _num(rel.get("speed")) else "") + (" in the air" if rel.get("air") else ""))
    out = []
    if _num(r.get("release_t")):
        out.append({"u": float(r["release_t"]), "lead": RELEASE_LEAD_S, "tier": 0,
                    "at": f"his crosshair {RELEASE_LEAD_S} s before the release, {what}"})
    if r.get("how") == "burst" and r.get("nade") != "molotov" and _num(r.get("t")):
        out.append({"u": float(r["t"]) - SETTLE_S, "lead": 0.0, "tier": 0, "at": f"his screen at the burst, {what}"})
    return out


def events(rows: list, n: int = FRAMES) -> list[dict]:
    """The moments of the util rows worth a frame (see the module), at most n."""
    tiers: list[list[list[dict]]] = [[], [], []]
    for r in _throws(rows):
        if ms := _moments(r):
            tiers[2 if r.get("useful") else 0 if r.get("first") else 1].append(ms)
    got: list[list[dict]] = []
    for t in tiers:
        got += nadeframes._fit(t, n - sum(map(len, got)))
    return [m for ms in got for m in ms]


GRENADE = {"nades": (nadereview.NOTE, nadereview.throws, nadeframes.events), "util": (UTIL_NOTE, releases, events)}
GRENADE |= {k: GRENADE["nades"] for k in KINDS}   # smokes, flashes, mollies: the lineups drill on one kind


def note(drill: object) -> str | None:
    """The first_shots note of a grenade drill (none read), None for any other drill."""
    return GRENADE[drill][0] if drill in GRENADE else None


def brief(drill: object, rows: list) -> dict:
    """The brief's "throws" of a grenade drill, {} for any other."""
    return {"throws": GRENADE[drill][1](rows)} if drill in GRENADE else {}
