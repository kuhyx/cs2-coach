"""The learn mark moves to his proven aim when it differs from the book (NadeDrill Proven.cs, review
1797862708: "T Molotov to Clear Close Mid Corners" landed centred 7 times at dpitch/dyaw -7.4/+9.0
within 0.4°, while the yellow cross and every learn drift still went by the book's angle).

Once MIN or more of a session's centred landings of a lineup (landed, grade "centred", no rush, aimed by
himself with an upright body: coach.nadeknifeback, why there) sit within SPREAD of one of them on both axes
(the biggest such group, the earliest on a tie) and their mean is more than FAR_DEG (hypot) off the book, that
row logs "proven": true and the lineup's angles are that mean from then on in the session ("aim_ref": "own" and
"book_ang" on its later rows). A knife-edge lineup moves to its safer aim the same way (coach.nadeknifeback).
Only while its angles are the book's: a lineup made his own picture (coach.nadeownpic) first is never proven.
The self-test's bot throws on the book, so no lineup of it is proven.
"""
from __future__ import annotations

import math
from collections.abc import Sequence

MIN = 5           # Proven.Min
SPREAD = 1.0      # Proven.Spread, each axis
FAR_DEG = 5.0     # Proven.FarDeg


def _wrap(d: float) -> float:
    return (d % 360 + 540) % 360 - 180


def centre(aims: Sequence[Sequence[float]], least: int = MIN, spread: float = SPREAD, far: float = FAR_DEG) -> list[float] | None:
    """The mean [dpitch, dyaw] of the biggest group (`least` or more) within `spread` of its first, when more
    than `far` off; None: none. coach.nadeknifeback asks it for a safer aim with its own, smaller limits."""
    groups = [[b for b in aims if within(b, a, spread)] for a in aims]
    best = max(groups, key=len, default=[])
    if len(best) < least:
        return None
    m = [sum(x[0] for x in best) / len(best), _wrap(best[0][1] + sum(_wrap(x[1] - best[0][1]) for x in best) / len(best))]
    return m if math.hypot(*m) > far else None


def within(a: Sequence[float], b: Sequence[float], deg: float) -> bool:
    """`a` within `deg` of `b` on both axes, yaw across the wrap."""
    return abs(a[0] - b[0]) <= deg and abs(_wrap(a[1] - b[1])) <= deg


def proven(rows: list[dict]) -> list[int]:
    """The indexes in `rows` (results.jsonl's, in order) of the rows that move their lineup to his proven aim, or a
    knife-edge one to its safer aim (coach.nadeknifeback: one log, one move a session)."""
    from coach import nadeknifeback   # it imports this module
    return [i for i, w in enumerate(nadeknifeback.replay(rows)) if w.move]


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's throw rows, in order: proven exactly where the rule says, the lineup's later
    rows in its own frame with the book's angles."""
    want = proven(rows)
    keys = {(rows[i].get("session"), rows[i].get("label")): i for i in want}
    later = all(r.get("aim_ref") == "own" and isinstance(r.get("book_ang"), list)
                for j, r in enumerate(rows) if (r.get("session"), r.get("label")) in keys
                and j > keys[(r.get("session"), r.get("label"))])
    return [(f"a lineup moved to his proven aim exactly when {MIN} centred landings sat within {SPREAD:g}°, "
             f"over {FAR_DEG:g}° off the book, or a knife-edge one had a safer aim (proven), its later rows aim_ref own with book_ang",
             [i for i, r in enumerate(rows) if r.get("proven")] == want and later)]
