"""Trade drill: a tighter window on the spots he has mastered (plugins/TradeDrill/Model.Master.cs, TradeDrill.Master.cs).

Review 1797865499: laps 3 to 6 had only 2 misses, both at Bombsite A, and most reps ended far inside the 5 s window
(2.2 s on average), so the late laps mostly repeated what he had learned. After MASTER_TRADES full-speed trades at a
spot this session its window is the median of his kill times there plus SLACK_S. A kill past it flashes "Slow 2.6".

Review 1798831481: 11 kills were slow, 5 of them within 0.1 s of the window (one by 0.01 s), and each repeated its spot
and did not count toward clearing it, so a real trade felt like a failure. A slow kill is a trade like any other: the
gate, the ladder, the weak spots and the lap's run of full-speed trades all count it. It only brings its spot again at
once, and that once a spot a lap. The slack went from 0.4 s to 0.6 s, which leaves 4 of those 11.

Every row logs "window_s" (null: none), "slow" and "streak" (the spot's full-speed trades in a row this lap); score()
reports the slow kills and the reps that had a window.
"""
from __future__ import annotations

from collections import Counter
from statistics import median

from coach import tradelap, tradestage

MASTER_TRADES = 3   # full-speed trades at a spot before its window (Model.Master.cs MasterTrades)
SLACK_S = 0.6       # over his median kill time there (MasterSlackS)
TEST_TRADES = 1     # the self-test's (TradeDrill.Master.cs TestMasterTrades), only from lap TEST_LAP
TEST_LAP = 3
TOL_S = 0.015       # both sides round to 0.01
WINDOW = "each rep's window was his median full-speed kill time at the spot plus 0.6 s, and a kill past it was slow"
AGAIN = "a slow kill brought its spot again at once"
COUNTS = "every rep logged its spot's full-speed trades in a row of the lap, a slow kill counted like any trade"


def window(kills: list[float], trades: int = MASTER_TRADES) -> float | None:
    """The spot's window after these full-speed kill times."""
    return median(kills) + SLACK_S if len(kills) >= trades else None


def score(reps: list[dict]) -> dict:
    """The kills past a mastered spot's window, and the reps that had one."""
    return {"slow_kills": sum(bool(r.get("slow")) for r in reps),
            "window_reps": sum(r.get("window_s") is not None for r in reps)}


def fine(r: dict, want: float | None) -> bool:
    """The row logged that window, and slow by it."""
    got = r.get("window_s")
    if "window_s" not in r or (got is None) != (want is None):
        return False
    if got is None or want is None:
        return r.get("slow") is False
    return abs(got - want) <= TOL_S and r.get("slow") is (bool(r.get("traded")) and r["secs"] > got)


def owes(r: dict, spent: set) -> bool:
    """A slow kill that brings its spot again (Model.Master.cs SlowAgain), for a rep with a try left: the spot's first
    such one of the lap, and not one that cleared it. Adds it to `spent`, the spots whose repeat of the lap is used."""
    k = (tradelap.lap(r), r.get("spot"))
    if not r.get("slow") or k in spent or r.get("streak", 0) >= tradelap.LAP_WINS:
        return False
    spent.add(k)
    return True


def streaks(rs: list[dict]) -> list[int]:
    """Per counted rep, its spot's full-speed trades in a row of its lap after it (Model.Lap.cs Tally): a non-trade
    starts again, a trade against a slowed killer leaves it."""
    run: Counter = Counter()
    out = []
    for r in rs:
        k = (tradelap.lap(r), r.get("spot"))
        if not r.get("traded"):
            run[k] = 0
        elif tradestage.stage(r) >= tradestage.TOP:
            run[k] += 1
        out.append(run[k])
    return out


def checks(rs: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's, over its counted reps: the rule replayed, and one slow kill's repeat seen."""
    kills: dict = {}
    ok = bool(rs)
    for r in rs:
        k = kills.setdefault(r.get("spot"), [])
        full = tradestage.stage(r) >= tradestage.TOP
        ok &= fine(r, window(k, TEST_TRADES) if full and tradelap.lap(r) >= TEST_LAP else None)
        if full and r.get("traded") and "secs" in r:
            k.append(r["secs"])
    again = any(a.get("slow") and b.get("spot") == a.get("spot") and b.get("run") == a.get("run", 1) + 1
                for a, b in zip(rs, rs[1:]))
    counts = any(r.get("slow") for r in rs) and [r.get("streak") for r in rs] == streaks(rs)
    return [(WINDOW, ok), (AGAIN, again), (COUNTS, counts)]
