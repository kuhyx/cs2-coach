"""Trade drill laps: the whole block, a second lap of the weak spots (plugins/TradeDrill/Model.Lap.cs).

Review 1797609176: all 10 spots cleared 5.8 min into a 20 min block (credited 6, open 14); Under A cleared on 2
trades after 8 losses. The peeks drill's laps (idea 1797519465-4) ported: the session ends only on "timeup", never
"complete". Once every spot of a lap is cleared, the next lap holds the spots traded under WEAK_PCT % of their
reps this session (any stage; none: every spot), the nearest first (coach.tradeband's order), and each needs
LAP_WINS full-speed trades in a row (a non-trade starts its run again). Every row logs its "lap" (a row without
one: lap 1), and coach.tradedrill.score reports traded_pct for each lap ("laps"). A spot parked in a lap
(coach.tradepark: not cleared in its cap of reps) is done for that lap and opens the next; its first row there
logs "parked". The self-test may end in lap k + 1 before such a spot came back (two parked in lap k, the lap opens
with the first, TestCovered ends it after one rep): one that took exactly its cap of reps in lap k and has no row in
that last lap counts as parked too.
"""
from __future__ import annotations

from collections import Counter

from coach import tradestage

LAP_WINS = 2      # full-speed trades in a row a spot needs after lap 1
WEAK_PCT = 60     # spots traded under this % of their reps go into the next lap (the drill's gate)
CAME = (f"laps 2 and 3 came once every spot was cleared or parked, with the parked ones and those traded under {WEAK_PCT} % "
        "(none: all), a parked one first, else the nearest")
ONE = f"in a later lap one trade did not clear a spot ({LAP_WINS} in a row)"
BROKE = "in a later lap a miss after a trade started the spot's run again"
RUNS = f"later laps by the rule: no spot played on after {LAP_WINS} trades in a row, a lap over once all were or were parked"
ENDED = "every row logged its lap, and the plugin ended it timeup, never complete"


def lap(r: dict) -> int:
    n = r.get("lap")
    return n if isinstance(n, int) else 1


def weak(reps: list[dict], pct: int = WEAK_PCT) -> set:
    """The spots traded under `pct` % of their reps."""
    tries, traded = Counter(r.get("spot") for r in reps), Counter(r.get("spot") for r in reps if r.get("traded"))
    return {s for s, n in tries.items() if 100 * traded[s] < pct * n}


def score(reps: list[dict]) -> list[dict]:
    """Per lap: its reps, full-speed reps, full-speed trades and traded_pct (the drill metric's rule)."""
    out = []
    for n in sorted({lap(r) for r in reps}):
        top = tradestage.full([r for r in reps if lap(r) == n])
        t = sum(bool(r.get("traded")) for r in top)
        out.append({"lap": n, "reps": sum(lap(r) == n for r in reps), "full_reps": len(top), "traded": t,
                    "traded_pct": round(100 * t / len(top), 1) if top else None})
    return out


def checks(rows: list[dict], park: int | None = None) -> list[tuple[str, bool]]:
    """The self-test's lap checks over every row (Model.Lap.cs's rule replayed); `park`: its cap of reps a lap
    (coach.tradepark.TEST_PARK; None: a spot is parked only once its row back says so)."""
    reps = [r for r in rows if "result" in r]
    laps = sorted({lap(r) for r in reps})
    spots = {r.get("spot") for r in reps}
    came, one, broke, runs = len(laps) >= 3, False, False, len(laps) > 1
    def parked(k: int) -> set:  # the spots parked in lap k: their first row of lap k + 1 says so
        return {r.get("spot") for r in reps if lap(r) == k + 1 and r.get("parked")}
    for k in laps[1:]:
        want = (weak([r for r in reps if lap(r) < k]) | parked(k - 1)) or spots
        this = [r for r in reps if lap(r) == k]
        got = {r.get("spot") for r in this}
        first = bool(this[0].get("parked")) if parked(k - 1) else this[0].get("spot") == min(want)
        came &= got <= want and first and (k == laps[-1] or got == want)
        run: dict = {}
        for r in this:
            n = run.get(r.get("spot"), 0)
            runs &= n < LAP_WINS
            one |= n == 1
            if r.get("traded") and tradestage.stage(r) >= tradestage.TOP:
                run[r.get("spot")] = n + 1
            elif not r.get("traded"):
                broke |= n > 0
                run[r.get("spot")] = 0
        nxt = {r.get("spot") for r in reps if lap(r) == k + 1}
        tries = Counter(r.get("spot") for r in this)  # the session ended before a spot parked here came back
        cut = {s for s, n in tries.items() if n == park and s not in nxt} if k + 1 == laps[-1] else set()
        runs &= k == laps[-1] or all(run.get(s, 0) >= LAP_WINS or s in parked(k) | cut for s in got)
    ends = [r for r in rows if r.get("event") in ("complete", "timeup")]
    logged = [r for r in rows if "result" in r or r.get("event") in ("late_kill", "complete", "timeup")]
    return [(CAME, came), (ONE, one), (BROKE, broke), (RUNS, runs),
            (ENDED, bool(ends) and all(isinstance(r.get("lap"), int) for r in logged)
             and all(r["event"] == "timeup" for r in ends))]
