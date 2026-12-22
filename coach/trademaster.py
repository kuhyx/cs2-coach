"""Trade drill: a tighter window on the spots he has mastered (plugins/TradeDrill/Model.Master.cs, TradeDrill.Master.cs).

Review 1797865499: laps 3 to 6 had only 2 misses, both at Bombsite A, and most reps ended far inside the 5 s window
(2.2 s on average), so the late laps mostly repeated what he had learned. After MASTER_TRADES full-speed trades at a
spot this session its window is the median of his kill times there plus SLACK_S. A kill past it flashes "Slow 2.6" and
brings the spot again at once, as a miss does; it adds nothing to the lap's run and does not start it again. It is
still a trade: the gate, the ladder and the weak spots are judged on the 5 s window. Every row logs "window_s" (null:
none) and "slow"; score() reports the slow kills and the reps that had a window.
"""
from __future__ import annotations

from statistics import median

from coach import tradelap, tradestage

MASTER_TRADES = 3   # full-speed trades at a spot before its window (Model.Master.cs MasterTrades)
SLACK_S = 0.4       # over his median kill time there (MasterSlackS)
TEST_TRADES = 1     # the self-test's (TradeDrill.Master.cs TestMasterTrades), only from lap TEST_LAP
TEST_LAP = 3
TOL_S = 0.015       # both sides round to 0.01
WINDOW = "each rep's window was his median full-speed kill time at the spot plus 0.4 s, and a kill past it was slow"
AGAIN = "a slow kill brought its spot again at once"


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
    return [(WINDOW, ok), (AGAIN, again)]
