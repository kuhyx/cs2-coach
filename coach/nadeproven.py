"""The learn mark moves to his proven aim when it differs from the book (NadeDrill Proven.cs, review
1797862708: "T Molotov to Clear Close Mid Corners" landed centred 7 times at dpitch/dyaw -7.4/+9.0
within 0.4°, while the yellow cross and every learn drift still went by the book's angle).

Once MIN or more of a session's centred landings of a lineup (landed, grade "centred", no rush, the row's
dpitch/dyaw) sit within SPREAD of one of them on both axes (the biggest such group, the earliest on a
tie) and their mean is more than FAR_DEG (hypot) off the book, that row logs "proven": true and the
lineup's angles are that mean from then on in the session ("aim_ref": "own" and "book_ang" on its later
rows). Only while its angles are the book's: a lineup made his own picture (coach.nadeownpic) first is
never proven. The self-test's bot throws on the book, so no lineup of it is proven.
"""
from __future__ import annotations

import math

MIN = 5           # Proven.Min
SPREAD = 1.0      # Proven.Spread, each axis
FAR_DEG = 5.0     # Proven.FarDeg


def _wrap(d: float) -> float:
    return (d % 360 + 540) % 360 - 180


def centre(aims: list[list[float]]) -> list[float] | None:
    """The mean [dpitch, dyaw] of the biggest group (MIN or more) within SPREAD of its first, when more than
    FAR_DEG off; None: none."""
    groups = [[b for b in aims if abs(b[0] - a[0]) <= SPREAD and abs(_wrap(b[1] - a[1])) <= SPREAD] for a in aims]
    best = max(groups, key=len, default=[])
    if len(best) < MIN:
        return None
    m = [sum(x[0] for x in best) / len(best), _wrap(best[0][1] + sum(_wrap(x[1] - best[0][1]) for x in best) / len(best))]
    return m if math.hypot(*m) > FAR_DEG else None


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def proven(rows: list[dict]) -> list[int]:
    """The indexes in `rows` (results.jsonl's, in order) of the rows that move their lineup to his proven aim."""
    aims: dict[tuple, list[list[float]]] = {}
    moved: set[tuple] = set()
    out = []
    for i, r in enumerate(rows):
        key = (r.get("session"), r.get("label"))
        if r.get("label") is None or key in moved:
            continue
        if (r.get("result") == "landed" and r.get("grade") == "centred" and r.get("rush") is not True
                and _num(r.get("dpitch")) and _num(r.get("dyaw"))):
            aims.setdefault(key, []).append([r["dpitch"], r["dyaw"]])
        if r.get("own_pic"):
            moved.add(key)
        elif centre(aims.get(key, [])) is not None:
            moved.add(key)
            out.append(i)
    return out


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's throw rows, in order: proven exactly where the rule says, the lineup's later
    rows in its own frame with the book's angles."""
    want = proven(rows)
    keys = {(rows[i].get("session"), rows[i].get("label")): i for i in want}
    later = all(r.get("aim_ref") == "own" and isinstance(r.get("book_ang"), list)
                for j, r in enumerate(rows) if (r.get("session"), r.get("label")) in keys
                and j > keys[(r.get("session"), r.get("label"))])
    return [(f"a lineup moved to his proven aim exactly when {MIN} centred landings sat within {SPREAD:g}°, "
             f"over {FAR_DEG:g}° off the book (proven), its later rows aim_ref own with book_ang",
             [i for i, r in enumerate(rows) if r.get("proven")] == want and later)]
