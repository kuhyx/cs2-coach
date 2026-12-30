"""Book lineups that land on one spot: one way at a time, the easiest first, until it is mastered
(review 1797595598: 6 of the 10 spots served were smokes for the same Window, from T Spawn and
its variants plus the Trash Can; 16 of 26 throws on one call, 1 landed).

Ways: the same side and grenade, and either the same "target" in cs2util's book or landing within
SPREAD x the lineup's radius of each other; a group is every lineup linked so (as coach.nadesets
links a set by where they stand). The target counts because one call's smokes can burst further
apart: A Short From Outside Long and From Drum, 185 u, were no ways of each other, so the
knife-edge first one had no swap (coach.nadefragile.swaps, review 1798458821). The easiest
first (key()): standing < crouching < standing jumpthrow < crouch jumpthrow, then the book's
difficulty. coach.nadeplan.plan() serves of a group only its mastered ways (reviews) and the
first not yet mastered; the others are alternates and wait, so they unlock one at a time. A set
(coach.nadesets) brings its siblings whole, except one whose landing spot has another way not yet
mastered: that sibling waits with the alternates. Each way served gets "ways": [k, n] and its
callout ", k of n ways" ("Smoke: Window, 1 of 6 ways"); the NadeDrill plugin (Ways.cs) shows it.
"""
from __future__ import annotations

import math

from coach import nadesets

SPREAD = 1.5   # x the radius between two lineups' landing points: one landing spot
DIFFICULTY = ["easy", "medium", "hard"]


def _same(a: dict, b: dict) -> bool:
    if a.get("side") != b.get("side") or a["nade"] != b["nade"]:
        return False
    la, lb, r = a.get("land"), b.get("land"), max(a.get("radius") or 0, b.get("radius") or 0)
    return bool(a.get("target")) and a["target"] == b.get("target") \
        or isinstance(la, list) and isinstance(lb, list) and r > 0 and math.dist(la, lb) <= SPREAD * r


def key(s: dict) -> tuple[int, int]:
    """Easiest first: standing, crouching, standing jumpthrow, crouch jumpthrow; then difficulty."""
    d = s.get("difficulty")
    return 2 * (s.get("how") == "jumpthrow") + (s.get("move") == "crouching"), DIFFICULTY.index(d) if d in DIFFICULTY else 1


def ways(book: list[dict], mastered: set[str], bad: set[str] = frozenset()) -> tuple[set[str], dict[str, list[int]]]:
    """(the labels that wait, label -> [k, n] for each way of a group of 2 or more served). A `bad`
    way (coach.nadeselfflash: it blinds him) is never the one served: the next way is, and it waits."""
    wait, out = set(), {}
    for g in nadesets.sets(book, _same):
        g = sorted(g, key=key)   # stable: the book's order among equals
        now = next((s["label"] for s in g if s["label"] not in mastered | bad), None)
        for k, s in enumerate(g, 1):
            if s["label"] not in bad and (s["label"] in mastered or s["label"] == now):
                out[s["label"]] = [k, len(g)]
            else:
                wait.add(s["label"])
    return wait, out


def call(x: dict) -> dict:
    """`x` with its way in its callout: "Smoke: Window, 1 of 6 ways" (none: as it is)."""
    w = x.get("ways")
    return x | {"callout": f"{x['callout']}, {w[0]} of {w[1]} ways"} if w else x
