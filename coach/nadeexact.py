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
land or no burst).

With no exact land yet, his first landing on the mark (on_mark(): within NEAR on both axes, his feet on
the spot) lends its burst until an exact one lands, mark()'s "exact_near", and an on-the-mark or exact
landing with nothing to be graded by is graded by its own burst, so it is centred (review 1798458821:
B Doors From Upper Tunnels left the session on three edge landings, the last 0.0° and 0.15° off the
angles and 49 u from the book's centre, the limit 45 u). Of his 256 other landings within NEAR in
lineups with an exact land, 249 burst under the centred threshold of it.

In a self-test only the TEST copy (stage()'s, Spot.ExactTest) is graded so: the bot's view is TEST_DEG
off on its first try (EdgeHelp.cs TestEdgeAim), its throw exact and about 178 u from the book's centre.
The own-centre copy logs a staged far point that never centres it.
"""
from __future__ import annotations

import math
from collections.abc import Callable

from coach import nadecentre, nadeedge, nadestand

DEG, NEAR = 0.1, 0.3     # the plugin's Exact.Deg, NearDeg
TEST_DEG = 0.2           # Exact.TestDeg
SAY = 8.0                # StandOff.Say: units his feet may be off the spot
TEST = " (exact land)"   # the self-test's copy
UP = 5000.0              # units: the own-centre copy's staged exact land, this far above its target


def exact(r: dict, deg: float = DEG) -> bool:
    """A landed throw, not rushed, released within `deg` of the angles on both axes."""
    a = (r.get("dpitch"), r.get("dyaw"))
    return r.get("rush") is not True and r.get("result") == "landed" and all(isinstance(x, (int, float)) and abs(x) <= deg + 1e-9 for x in a) \
        and isinstance(r.get("land"), list) and len(r["land"]) == 3


def on_mark(r: dict) -> bool:
    """A landing with his aim within NEAR and his feet on the spot: the row's "exact_near" (an older row:
    its aim and its feet, if logged; one that became his own picture has its aim against that: no)."""
    if "exact_near" in r:
        return r["exact_near"] is True and exact(r, math.inf)
    return exact(r, NEAR) and r.get("own_pic") is not True and (nadestand.off(r) or 0.0) <= SAY


def point(label: str, rows: list[dict], ok: Callable[[dict], bool] = exact) -> list[float] | None:
    """Where the first throw of `label` in `rows` that is `ok` burst; None: none yet."""
    return next((list(r["land"]) for r in rows if r.get("label") == label and ok(r)), None)


def mark(pick: list[dict], rows: list[dict]) -> list[dict]:
    """A session's spots, each with its "exact_land" once his past rows have one, else a lent one ("exact_near")."""
    return [{**s, "exact_land": p} if (p := point(s["label"], rows)) else
            {**s, "exact_land": p, "exact_near": True} if (p := point(s["label"], rows, on_mark)) else s for s in pick]


def expected(rows: list[dict], test: bool = True) -> list[tuple[list[float] | None, float | None]]:
    """Per row (in order): its ("exact_land", "exact_dist") as the plugin logs them, rounded to 0.1 u;
    `test`: a self-test's rows, only the TEST copy's (the staged one is not here). Exact.At's order: the
    exact land, this landing's own burst if exact, the lent land, its own burst."""
    seen: dict[tuple, list] = {}
    lent: dict[tuple, list] = {}
    out = []
    for r in rows:
        key, land = (r.get("session") if test else None, r.get("label")), r.get("land")
        own = land if on_mark(r) else None
        p = None
        if not test or str(r.get("label")).endswith(TEST):
            p = seen.get(key) or (own if exact(r) else None) or lent.get(key) or own
        if own:
            lent.setdefault(key, list(own))
        out.append((None if p is None else [round(x, 1) for x in p], None if p is None or not land else round(math.dist(land, p), 1)))
        if exact(r):
            seen.setdefault(key, list(land))
    return out


def stage(centre: list[dict]) -> list[dict]:
    """coach.nadecentre.stage's copy with a far "exact_land" staged (read and logged, never centring
    it), and TEST: the same throw graded by its landings on the mark; none without one."""
    return [x for s in centre for x in ({**s, "exact_land": [s["land"][0], s["land"][1], s["land"][2] + UP]},
            {**s, "label": s["label"].removesuffix(nadecentre.TEST) + TEST, "centre_test": False, "exact_test": True})]


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's reps (those with "landed"), in order."""
    want = expected(rows)
    mine = [(r, w) for r, w in zip(rows, want) if str(r.get("label")).endswith(TEST) and r.get("landed") and "exact_land" in r]
    first = mine[0][0] if mine else {}
    far = [r for r in rows if str(r.get("label")).endswith(nadecentre.TEST) and r.get("landed")]
    other = [r for r in rows if not str(r.get("label")).endswith((TEST, nadecentre.TEST))]
    return [(f"a landing {TEST_DEG}° off the angles, an edge by the book, was graded by its own burst with no exact land yet: "
             "centred (\"exact_near\", \"exact_dist\" 0), and so the later ones by it or the first exact one; no other copy's was; "
             "the rule held on B Doors' three (exact_rule_ok)",
             len(mine) > 1 and not exact(first) and first["exact_dist"] == 0
             and not nadeedge.centred(first["dist"], first["nade"])
             and all(r.get("exact_near") is True and r.get("grade") == "centred" for r, _ in mine)
             and not any(r.get("exact_near") for r in far + other)
             and all(r.get("exact_rule_ok") is True for r in rows if "exact_land" in r)
             and all(nadecentre._near(r["exact_land"], c) and nadecentre._near(r.get("exact_dist"), d) for r, (c, d) in mine)),
            ("a staged exact land was read and logged, far from the burst, and left its grade to the book and own centre",
             bool(far) and all(isinstance(r.get("exact_land"), list) and (r.get("exact_dist") or 0) > UP / 2 for r in far)
             and all(r.get("exact_land") is None for r in other))]
