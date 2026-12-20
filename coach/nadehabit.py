"""His match habits in the lineups drill (review 1797577730): the book lineups he throws in
matches come first, and one habit spot is one spot.

His own throws are not offered (kuhy: "my own throws are silly"), but the spots he throws a
nade at in matches (coach.nadedrill: demo throws grouped by side, kind and burst, HABIT or more
a spot, "source": "demo") say which book lineups he needs first. near(): the book lineups of
the same nade and side that burst within NEAR x the habit's radius of its mean burst;
coach.nadeplan.plan() takes them first among the never-thrown ones of the unlocked technique,
each with "habit": his match throws there (the session's plan counts them; the HUD's call line
stays as it is, kuhy 2026-12-18: one instruction line).

merge(): the grouping takes a throw into the first group whose first burst is within LAND_R,
so one spot could split in two (review 1797577730: spots 3 and 4, both "T smoke from Bombsite
B", targets about 90 u apart; spot 4's first throw, the same smoke, was a guess 270 u off).
Groups of HABIT or more of one side and kind whose mean bursts are within NEAR x LAND_R are one.
"""
from __future__ import annotations

import math
import statistics

from coach import gamelog
from coach.peekreplay import pretty

NEAR = 1.5   # x the landing radius: one spot


def _mean(g: list[dict]) -> list[float]:
    return [statistics.fmean(t["land"][i] for t in g) for i in range(3)]


def merge(gs: list[list[dict]], least: int) -> list[list[dict]]:
    """`gs` (coach.nadedrill.groups) with the groups of `least` or more throws of one side and kind
    whose mean bursts are within NEAR x LAND_R joined (the first one keeps its place)."""
    from coach.nadedrill import kind  # nadedrill imports this module
    gs = [list(g) for g in gs]
    joined = True
    while joined:
        joined = False
        for i, a in enumerate(gs):
            for j in range(i + 1, len(gs)):
                b, k = gs[j], kind(a[0]["nade"])
                if len(a) >= least and len(b) >= least and (a[0].get("side"), k) == (b[0].get("side"), kind(b[0]["nade"])) \
                        and math.dist(_mean(a), _mean(b)) <= NEAR * gamelog.LAND_R[k]:
                    a += gs.pop(j)
                    joined = True
                    break
            if joined:
                break
    return gs


def near(book: list[dict], ss: list[dict], least: int) -> dict[str, int]:
    """Book lineup label -> his match throws at the habit spot (of `ss`, "source": "demo", `least`
    or more) it lands on: the same nade and side (either unknown: any), its burst within NEAR x
    the habit's radius of the habit's; the most thrown habit when several."""
    out: dict[str, int] = {}
    for h in ss:
        if h.get("source") != "demo" or (h.get("count") or 0) < least or not h.get("land"):
            continue
        for b in book:
            sides = {b.get("side"), h.get("side")}
            if b.get("nade") == h["nade"] and b.get("land") and (len(sides) == 1 or None in sides) \
                    and math.dist(b["land"], h["land"]) <= NEAR * h["radius"]:
                out[b["label"]] = max(out.get(b["label"], 0), h["count"])
    return out


def _known(book: list[dict], k: str, land: list[float]) -> bool:
    from coach.nadedrill import kind
    return any(kind(s.get("nade", "")) == k and math.dist(s["pos"], land) <= gamelog.LAND_R[k] for s in book)


def spot(mp: str, g: list[dict], book: list[dict]) -> dict:
    """A habit group (coach.nadedrill.groups) as a spot, "source": "demo"; "learned": a practice
    lineup (data/lineups.json, `book`) lands there."""
    from coach.nadedrill import NAMES, kind, weapon
    k = kind(g[0]["nade"])
    land = [round(statistics.fmean(t["land"][i] for t in g), 1) for i in range(3)]
    rep = min(g, key=lambda t: math.dist(t["land"], land))
    x, y, z, yaw, pitch = rep["from"]
    side = rep.get("side")
    return {"map": mp, "nade": k, "weapon": weapon(k, side), "side": side,
            "label": f"{side or '?'} {NAMES[k]} from {pretty(rep.get('place'))}", "count": len(g),
            "pos": [x, y, z], "ang": [pitch, yaw], "land": land, "radius": gamelog.LAND_R[k],
            "vel": rep.get("vel") or [0.0, 0.0, 0.0], "air": rep.get("air_s"), "source": "demo",
            "learned": _known(book, k, land)}
