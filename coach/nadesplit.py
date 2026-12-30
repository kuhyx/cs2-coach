"""Where his landings and misses of a fragile lineup split cleanly, the mark moves off the edge (NadeDrill
KnifeSplit.cs, idea 1798456040-2: Apartments Window landed 0.10 to 0.71° below the mark and missed at 0.00° or
above, or at 0.99° below; Jungle&Connector landed 0.20° above to 0.04° below and bounced 0.12 and 0.14° below).

split(), after coach.nadeknifeback's safer aim: LANDS landings and, per axis, MISSES misses or bounces within
BESIDE of the landed box on the other axis. A miss inside this axis's range but outside the box on the other is
that other axis's miss and says nothing here. None of the rest inside the range: the mark goes to its middle
(misses on both sides) or to the landed end away from them (only an end BACKED landings share within SPREAD), and
only BESIDE or more clear of every one of them.
Only throws he aimed himself with his body upright, misses with nothing but the aim in their why.
"""
from __future__ import annotations

import re
from typing import Any

from coach import nadeknife

LANDS, MISSES, BESIDE, EPS = 4, 2, 0.2, 1e-9   # KnifeLog.SplitLands, SplitMisses, SplitBeside
BACKED, SPREAD = 2, 0.3   # KnifeLog.SafeMin, SafeSpread
AIM_ONLY = re.compile(r"(aim \d+(\.\d+)?° (more )?(HIGHER|LOWER|LEFT|RIGHT)|\d+(\.\d+)?° more (LEFT|RIGHT))")


def add(up: list, off: list, r: dict, a: tuple[float, float]) -> None:
    """An upright throw he aimed himself joins the landings `up` or the plain misses `off`."""
    res, f, why = r.get("result"), nadeknife.feet(r), r.get("why")
    if res == "landed":
        up.append(a)
    elif res in ("missed", "bounced") and f is not None and f <= nadeknife.FEET and isinstance(why, str) \
            and (not why or all(AIM_ONLY.fullmatch(p) for p in why.split(", "))):
        off.append(a)


def _axis(up: list, off: list, k: int) -> float:
    """The mark's move on axis `k`; 0: no clean split there."""
    j = 1 - k
    lo, hi = min(a[k] for a in up), max(a[k] for a in up)
    start, end = min(a[j] for a in up), max(a[j] for a in up)
    seen = [m[k] for m in off if start - BESIDE - EPS <= m[j] <= end + BESIDE + EPS
            and not (lo <= m[k] <= hi and not start <= m[j] <= end)]
    if len(seen) < MISSES or any(lo <= x <= hi for x in seen):
        return 0.0
    above, below = any(x > hi for x in seen), any(x < lo for x in seen)
    v = (lo + hi) / 2 if above and below else lo if above else hi
    if above != below and sum(abs(a[k] - v) <= SPREAD + EPS for a in up) < BACKED:
        return 0.0   # a lone end: no proof
    return v if all(abs(x - v) >= BESIDE - EPS for x in seen) else 0.0


def split(log: Any) -> list[float] | None:
    """A fragile lineup's (coach.nadeknifeback.Log) mark off the edge, [dpitch, dyaw] off the mark; None: no clean split."""
    if not log.fragile or len(log.up) < LANDS:
        return None
    to = [_axis(log.up, log.off, k) for k in (0, 1)]
    return to if any(to) else None
