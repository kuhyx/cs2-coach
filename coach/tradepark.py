"""Trade drill: a cap on how much of a lap one spot can take (plugins/TradeDrill/Model.Park.cs).

Review 1797609737: spot 2 (Bombsite A) took 20 of 68 reps (29 %) and kept coming back through the 3-try repeat,
while the 7 spots he already traded well got 26 between them. A spot not cleared after its PARK_REPS-th rep of the
current lap is parked: the lap goes on without it (its block's repeat too) and the next lap opens with it. The rep
that parks it flashes "parked: Bombsite A (6/20), back in lap 2" (traded of its reps this session); the spot's next
row, its first back, logs "parked": true. The self-test parks after TEST_PARK reps, so its 2 spots show it in time.

A parked spot never fills a lap alone (review 1798831481: 19 of the 54 reps from lap 3 on were Bombsite A). A lap
holds at least coach.tradelap.MIN_SPOTS spots; a spot once parked is not served twice in a row outside its miss
repeats (a "filler" rep comes between, no rep of the lap's cap); parked in two laps it rests for the session, its rep
row logs "rests" {"me", "killer"}, and opening() starts the next session of that map with it.
"""
from __future__ import annotations

from collections import Counter

from coach import tradefloor, tradelap, trademaster, tradereach

PARK_REPS = 8     # a spot's reps in a lap before it waits for the next (session "park_reps")
TEST_PARK = 3     # the self-test's: its staged misses park the second spot (TradeDrill.Test.cs)
BLOCK = 3                      # tries of a spot in a row (Model.cs Progress.Block)
REPEATED = "a missed spot came again at once, its run one more, up to 3 tries"
CHECK = (f"a spot got at most {TEST_PARK} reps a lap; one not cleared by then was parked: the next lap opened with it, "
         "its first row back logged parked")
ALONE = (f"later laps held {tradelap.MIN_SPOTS}+ spots (all, if fewer were left), a once-parked spot never came twice in a row "
         "outside its miss repeats, and a rested one never again")


def capped(reps: list[dict], park: int) -> list[bool]:
    """Per rep: it was its spot's `park`-th rep of its lap, the spot's last in the lap (cleared or parked)."""
    n: Counter = Counter()
    out = []
    for r in reps:
        k = (tradelap.lap(r), r.get("spot"))
        n[k] += not r.get("filler")
        out.append(not r.get("filler") and n[k] >= park)
    return out


def blocks(rs: list[dict], park: int = PARK_REPS) -> bool:
    """Progress.Next's rule replayed on the reps: after a miss (or a slow kill that owes its repeat, coach.trademaster
    owes) short of BLOCK tries in a row the next rep is the same spot, its run one more, unless that was its `park`-th
    rep of the lap; else its run is 1. One repeat must be seen (TradeDrill.Test.cs stages a miss)."""
    prev: dict | None = None
    run, ok, seen, last = 0, True, False, False
    spent: set = set()  # (lap, spot) that had its slow kill's repeat
    for r, cap in zip(rs, capped(rs, park)):
        again = (prev is not None and run < BLOCK and not last  # a filler stays cleared
                 and (not prev.get("traded") or (not prev.get("filler") and trademaster.owes(prev, spent))))
        run = run + 1 if again else 1
        ok &= (not again or r.get("spot") == prev["spot"]) and r.get("run") == run  # type: ignore[index]
        seen |= again
        prev, last = r, cap
    return seen and ok


def checks(rows: list[dict], park: int = TEST_PARK) -> list[tuple[str, bool]]:
    """Model.Park.cs's rule replayed on the self-test's rows: one row came back parked, and each such row is its
    spot's first in a lap that opened with a parked spot, after `park` reps of it in the lap before."""
    reps = [r for r in rows if "result" in r]
    n = Counter((tradelap.lap(r), r.get("spot")) for r in reps if not r.get("filler"))
    back = [r for r in reps if r.get("parked")]
    ok = bool(back) and max(n.values()) <= park
    for r in back:
        k, s = tradelap.lap(r), r.get("spot")
        this = [x for x in reps if tradelap.lap(x) == k]
        then = tradelap.after(this)  # it waits one rep if it was the last of the lap before
        before = [x for x in reps if tradelap.lap(x) < k]
        opened = this[0].get("parked") or (then.get("parked") and then.get("spot") == before[-1].get("spot"))
        ok &= bool(opened) and next(x for x in this if x.get("spot") == s) is r and n[(k - 1, s)] >= park
    return [(CHECK, ok), (ALONE, alone(reps))]


def alone(reps: list[dict]) -> bool:
    """ALONE's rule over the self-test's reps (a lap's spots are "lap_spots", 1-based, counted at its first rep: one
    may rest in the lap)."""
    once: set = set()
    rested: set = set()
    spots = {r.get("spot") for r in reps}
    ok = any(tradelap.lap(r) > 1 for r in reps)
    prev: dict = {}
    for r in reps:
        s, listed = r.get("spot"), r.get("lap_spots")
        once |= {s} if r.get("parked") else set()
        ok &= s not in rested and isinstance(listed, list)
        if ok and tradelap.lap(r) > tradelap.lap(prev):  # a later lap's first rep (no prev: lap 1)
            ok &= len(set(listed) - rested) >= min(tradelap.MIN_SPOTS, len(spots - rested))
        scaffold = r.get("scaffold") or prev.get("scaffold")  # its P250 reps stay on the spot (coach.tradescaffold)
        ok &= not (s in once and prev.get("spot") == s and r.get("run") == 1 and not scaffold)
        rested |= {s} if "rests" in r else set()
        prev = r
    return ok


def rested(mp: str, sessions: list[dict]) -> set:
    """The spots (coach.tradereach.key) that rested in the newest trade session on `mp` with a rep."""
    for h in reversed(sessions):
        if h.get("drill") != "trade" or h.get("map") != mp:
            continue
        reps = [r for r in h.get("rows") or [] if isinstance(r, dict) and "result" in r]
        if reps:
            return {tradereach.key(mp, r.get("label"), r["rests"].get("me"), r["rests"].get("killer"))
                    for r in reps if isinstance(r.get("rests"), dict)}
    return set()


def opening(mp: str, body: dict, start_spot: int, plan: dict, past: list[dict] | None) -> dict:
    """session()'s `body` with where it starts and its "plan": a crash's `start_spot`, else the first of its spots that
    rested last time (plan "first"). `past` given (a test's rows): his history is not read."""
    from coach import history  # here: coach.history imports the drills
    away = rested(mp, history.load()) if past is None else set()
    first = [(i, s) for i, s in enumerate(body["spots"], 1) if away and tradereach.key(
        mp, s.get("label"), (s.get("me") or {}).get("pos"), (s.get("killer") or {}).get("pos")) in away]
    if first and not start_spot:
        start_spot = first[0][0]
        plan = plan | {"first": [str(first[0][1].get("label")).removeprefix(tradefloor.PREFIX)]}
    return body | ({"start_spot": start_spot} if start_spot else {}) | ({"plan": plan} if plan else {})
