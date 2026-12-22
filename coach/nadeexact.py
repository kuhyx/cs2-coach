"""A landing graded against where the exact angles land (NadeDrill Exact.cs, review 1797863474: the
Triple molotov burst 92.2 u from the book's centre on throws at 0.0° error and all 9 landings were
graded EDGE; CAP_U is 60 u, so that lineup could never be centred, its retest never counted and it
never built a box of centred aims). Builds on idea 1797862708-3 (coach.nadecentre: 3 of a session's
landings burst together), which this keeps; this needs one landing and keeps it between sessions.

A lineup's exact land is where its first landed throw (result "landed", not rushed) released within
DEG of the angles on both axes (|dpitch| and |dyaw|, the row's 0.1°) burst: mark() gives each spot
of a session its "exact_land" from his past rows (point()), else the plugin takes the session's first.
LANDED and MISSED still go by the book's ring; a landing under the centred threshold of it is
"centred" too (coach.nadeedge.expected: the book's centre still centres), so the retests, edge_out
and the box go by that grade. The row logs "exact_land" (null: none) and "exact_dist" (null: no
land or no burst). In a self-test only the TEST copy (stage()'s, Spot.ExactTest) is graded by its
session's first, and the own-centre copy logs a staged far point that never centres it.
"""
from __future__ import annotations

import math

from coach import nadecentre

DEG = 0.1                # the plugin's Exact.Deg
TEST = " (exact land)"   # the self-test's copy
UP = 5000.0              # units: the own-centre copy's staged exact land, this far above its target


def exact(r: dict) -> bool:
    """A landed throw, not rushed, released within DEG of the angles on both axes."""
    a = (r.get("dpitch"), r.get("dyaw"))
    return r.get("rush") is not True and r.get("result") == "landed" and all(isinstance(x, (int, float)) and abs(x) <= DEG + 1e-9 for x in a) \
        and isinstance(r.get("land"), list) and len(r["land"]) == 3


def point(label: str, rows: list[dict]) -> list[float] | None:
    """Where the first exact throw of `label` in `rows` burst; None: none yet."""
    return next((list(r["land"]) for r in rows if r.get("label") == label and exact(r)), None)


def mark(pick: list[dict], rows: list[dict]) -> list[dict]:
    """A session's spots, each with its "exact_land" once his past rows have one."""
    return [{**s, "exact_land": p} if (p := point(s["label"], rows)) else s for s in pick]


def expected(rows: list[dict], test: bool = True) -> list[tuple[list[float] | None, float | None]]:
    """Per row (in order): its ("exact_land", "exact_dist") as the plugin logs them, rounded to 0.1 u;
    `test`: a self-test's rows, only the TEST copy's (its session's first; the staged one is not here)."""
    seen: dict[tuple, list] = {}
    out = []
    for r in rows:
        key, land = (r.get("session") if test else None, r.get("label")), r.get("land")
        p = seen.get(key) if not test or str(r.get("label")).endswith(TEST) else None
        out.append((None if p is None else [round(x, 1) for x in p], None if p is None or not land else round(math.dist(land, p), 1)))
        if exact(r):
            seen.setdefault(key, list(land))
    return out


def stage(centre: list[dict]) -> list[dict]:
    """coach.nadecentre.stage's copy with a far "exact_land" staged (read and logged, never centring
    it), and TEST: the same throw graded by its first exact landing; none without one."""
    return [x for s in centre for x in ({**s, "exact_land": [s["land"][0], s["land"][1], s["land"][2] + UP]},
            {**s, "label": s["label"].removesuffix(nadecentre.TEST) + TEST, "centre_test": False, "exact_test": True})]


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's reps (those with "landed"), in order."""
    want = expected(rows)
    mine = [(r, w) for r, w in zip(rows, want) if str(r.get("label")).endswith(TEST) and "exact_land" in r]
    far = [r for r in rows if str(r.get("label")).endswith(nadecentre.TEST) and r.get("landed")]
    other = [r for r in rows if not str(r.get("label")).endswith((TEST, nadecentre.TEST))]
    return [(f"a lineup's first landing released within {DEG}° of its angles graded the next ones by where it burst: "
             "the first edge, a later one centred with \"exact_land\" and \"exact_dist\" logged",
             any(r.get("grade") == "edge" and w[0] is None for r, w in mine)
             and any(r.get("grade") == "centred" and w[0] is not None for r, w in mine)
             and all(nadecentre._near(r["exact_land"], c) and nadecentre._near(r.get("exact_dist"), d) for r, (c, d) in mine)),
            ("a staged exact land was read and logged, far from the burst, and left its grade to the book and own centre",
             bool(far) and all(isinstance(r.get("exact_land"), list) and (r.get("exact_dist") or 0) > UP / 2 for r in far)
             and all(r.get("exact_land") is None for r in other))]
