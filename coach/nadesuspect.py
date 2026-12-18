"""Lineups whose target may be off (review 1797593309: misses with an empty why, the angles within
0.5°, on the ring, the jump and the button right, yet off: spot 14 at 118 and 126 u, spot 39 at
153, spot 34 at 312; the book's targets are cs2util's bursts, 94 to 151 u from the throw formula's).

A book lineup is "target_suspect" once 2+ of his throws there with an empty why (the plugin's
Spot.Why found nothing wrong, Release.cs) burst within NEAR of each other but off its ring
(more than its radius from its target). Only throws at its current target count: a row's "dist"
was measured from the target of its day, so one whose burst is not that far from today's target
was thrown at another one (tools/peekserver/nadecal.py staged it again since). The plugin shows
it on the HUD and its throws do not count (the row's "suspect": coach.nadedrill.score and
coach.nadeplan.stage leave them out) until nadecal stages its target again.
"""
from __future__ import annotations

import math

NEAR = 20.0   # units: bursts this close are the same throw, his hands repeating it
SAME = 1.0    # units: a row's dist this close to its burst's distance from today's target: thrown at it


def clean(s: dict, rows: list[dict]) -> list[dict]:
    """His misses at `s`'s current target with nothing wrong in their why."""
    out = []
    for r in rows:
        land, dist = r.get("land"), r.get("dist")
        if r.get("label") != s.get("label") or r.get("why") != "" or r.get("landed") is not False \
                or not isinstance(land, list) or len(land) != 3 or not isinstance(dist, (int, float)):
            continue
        if dist > s["radius"] and abs(math.dist(land, s["land"]) - dist) <= SAME:
            out.append(r)
    return out


def suspect(s: dict, rows: list[dict]) -> bool:
    ms = clean(s, rows)
    return any(math.dist(a["land"], b["land"]) <= NEAR for i, a in enumerate(ms) for b in ms[i + 1:])


def mark(pick: list[dict], rows: list[dict]) -> list[dict]:
    """A session's spots, each book lineup with its "target_suspect"."""
    return [{**s, "target_suspect": suspect(s, rows)} if s.get("source") == "book" else s for s in pick]


def labels(ss: list[dict], rows: list[dict]) -> set[str]:
    """The suspect book lineups' labels (nadecal stages their target again)."""
    return {s["label"] for s in ss if s.get("source") == "book" and suspect(s, rows)}
