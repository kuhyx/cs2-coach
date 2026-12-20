"""An edge landing does not pass a lineup (NadeDrill Clean.cs, review 1797577730: spot 4 "landed"
89.4 and 82.6 u off with a 90 u ring, two lands in a row, and passed; spot 3 drifted 4.3, 43.8,
54.6 u. A picture that only just hits the ring misses under match pressure).

At blind or test the two lands in a row (Tally.InARow) pass the lineup only if one of them burst
centred (the row's "grade", coach.nadeedge); the second edge land in a row is held instead: no
pass, the streak one short, one more blind try, the row's "edge_held" true. That try is the one
added: a third edge land in a row moves the spot on unpassed (the row's "edge_out") and queues a blind
retest (coach.naderetest) whose rows say "retest_why": "edge". Hints and fade climb on any landing. The coach's score gives "clean_of_5" (the centred lands among the last 5 tests,
coach.nadescore.clean) next to "landed_of_5", which stays the gate.
"""
from __future__ import annotations

BLIND = ("blind", "test")
WHY = "edge"   # the "retest_why" of the blind retest a spot moved on on the edge comes back with


def _plain(r: dict) -> bool:
    """A throw that moves the ladder (Tally.Record's: not shown, no void learn throw, no retest)."""
    return not r.get("shown") and not r.get("learn_void") and not r.get("retest")


def _edge(r: dict | None) -> bool:
    return bool(r and r.get("landed") and r.get("grade") == "edge")


def runs(rows: list[dict]) -> list[int]:
    """Per row (in order): the edge lands in a row at blind or test the plugin counts on it (Tally._edges):
    the plain throw before it on this visit of its spot (a visit starts at a "first" row) landed on the
    edge at the same level too (a level's change starts the run again); 0 for any other row."""
    last: dict[tuple, tuple[dict, int]] = {}
    out = []
    for r in rows:
        key = (r.get("session"), r.get("spot"))
        if r.get("first"):
            last.pop(key, None)
        prev, n = last.get(key, ({}, 0))
        run = (n if prev.get("level") == r.get("level") else 0) + 1 if _plain(r) and r.get("level") in BLIND and _edge(r) else 0
        out.append(run)
        if _plain(r):
            last[key] = (r, run)
    return out


def held(rows: list[dict]) -> list[bool]:
    """Per row: whether the plugin holds it, the second edge land in a row (or a later one) at blind or test."""
    return [n >= 2 for n in runs(rows)]


def moved(rows: list[dict]) -> list[bool]:
    """Per row: the third edge land in a row, the one that moves the spot on (row "edge_out", WHY retest)."""
    return [n > 2 for n in runs(rows)]


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's reps (those with "landed"), in order."""
    want, gone = held(rows), moved(rows)
    passed = [i for i, r in enumerate(rows) if r.get("passed") and r.get("level") in BLIND]
    back = [i for i, r in enumerate(rows) if r.get("retest") and r.get("retest_why") == WHY]
    out = [i for i, w in enumerate(gone) if w]
    return [("a blind or test pass had a centred land in its last two, a second edge land in a row was held "
             "(edge_held, no pass), no other row was",
             bool(passed) and all(not w for i, w in enumerate(want) if i in passed)
             and all(bool(r.get("edge_held")) == w and not (w and r.get("passed")) for r, w in zip(rows, want))),
            (f"a third edge land in a row moved its spot on (edge_out), and the spot came back as a blind retest "
             f'with retest_why "{WHY}"',
             bool(out) and all(bool(r.get("edge_out")) == g for r, g in zip(rows, gone))
             and [rows[i].get("label") for i in back] == [rows[i].get("label") for i in out]
             and all(i > j and rows[i].get("view") == "blind" for i, j in zip(back, out)))]
