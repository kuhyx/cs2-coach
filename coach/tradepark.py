"""Trade drill: a cap on how much of a lap one spot can take (plugins/TradeDrill/Model.Park.cs).

Review 1797609737: spot 2 (Bombsite A) took 20 of 68 reps (29 %) and kept coming back through the 3-try repeat,
while the 7 spots he already traded well got 26 between them. A spot not cleared after its PARK_REPS-th rep of the
current lap is parked: the lap goes on without it (its block's repeat too) and the next lap opens with it. The rep
that parks it flashes "parked: Bombsite A (6/20), back in lap 2" (traded of its reps this session); the spot's next
row, its first back, logs "parked": true. The self-test parks after TEST_PARK reps, so its 2 spots show it in time.
"""
from __future__ import annotations

from collections import Counter

from coach import tradelap, trademaster

PARK_REPS = 8     # a spot's reps in a lap before it waits for the next (session "park_reps")
TEST_PARK = 3     # the self-test's: its staged misses park the second spot (TradeDrill.Test.cs)
BLOCK = 3                      # tries of a spot in a row (Model.cs Progress.Block)
REPEATED = "a missed spot came again at once, its run one more, up to 3 tries"
CHECK = (f"a spot got at most {TEST_PARK} reps a lap; one not cleared by then was parked: the next lap opened with it, "
         "its first row back logged parked")


def capped(reps: list[dict], park: int) -> list[bool]:
    """Per rep: it was its spot's `park`-th rep of its lap, the spot's last in the lap (cleared or parked)."""
    n: Counter = Counter()
    out = []
    for r in reps:
        k = (tradelap.lap(r), r.get("spot"))
        n[k] += 1
        out.append(n[k] >= park)
    return out


def blocks(rs: list[dict], park: int = PARK_REPS) -> bool:
    """Progress.Next's rule replayed on the reps: after a miss (or a slow kill that owes its repeat, coach.trademaster
    owes) short of BLOCK tries in a row the next rep is the same spot, its run one more, unless that was its `park`-th
    rep of the lap; else its run is 1. One repeat must be seen (TradeDrill.Test.cs stages a miss)."""
    prev: dict | None = None
    run, ok, seen, last = 0, True, False, False
    spent: set = set()  # (lap, spot) that had its slow kill's repeat
    for r, cap in zip(rs, capped(rs, park)):
        again = (prev is not None and run < BLOCK and not last
                 and (not prev.get("traded") or trademaster.owes(prev, spent)))
        run = run + 1 if again else 1
        ok &= (not again or r.get("spot") == prev["spot"]) and r.get("run") == run  # type: ignore[index]
        seen |= again
        prev, last = r, cap
    return seen and ok


def checks(rows: list[dict], park: int = TEST_PARK) -> list[tuple[str, bool]]:
    """Model.Park.cs's rule replayed on the self-test's rows: one row came back parked, and each such row is its
    spot's first in a lap that opened with a parked spot, after `park` reps of it in the lap before."""
    reps = [r for r in rows if "result" in r]
    n = Counter((tradelap.lap(r), r.get("spot")) for r in reps)
    back = [r for r in reps if r.get("parked")]
    ok = bool(back) and max(n.values()) <= park
    for r in back:
        k, s = tradelap.lap(r), r.get("spot")
        this = [x for x in reps if tradelap.lap(x) == k]
        ok &= bool(this[0].get("parked")) and next(x for x in this if x.get("spot") == s) is r and n[(k - 1, s)] >= park
    return [(CHECK, ok)]
