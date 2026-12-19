"""The lineups drill's recall lap: lineups he knows come first, blind (review 1797683317: all 5
first throws were lineups already at "aim", 0 of 5 landed, 4 of them 10 to 15° off: a lineup he
got right with help in one session was not kept until the next).

A lineup "passed blind" on a day when a counted first throw of it landed (first, not shown, not
target_suspect, not a retest, its stage past "learn") or the plugin passed it ("passed", only
from a blind or test level). It is due for recall INTERVALS[k] days later (by date): k is the
recall lands in a row since its last recall miss (1, 3, then 7 days; 7 stays). A recall miss
resets k to 0 and it is due again only after it passes blind again (in that same session: the
plugin's ladder after a miss, the marks, then a blind test, is the aim-stage practice).

lap() puts up to RECALL due lineups (the most overdue first) at the front of nadeplan.plan()'s
pick, each "recall": true, "recall_n": [i, n]; those not in the pick come from the lineups it
could serve. NadeDrill (Recall.cs) says "REVIEW 2/4" for the spot's number on the HUD, flashes
"REVIEW 2/4: blind, from memory" at its start and logs "recall": true on its first throw's row.
score() gives review_landed and review_of next to landed_of_5.
"""
from __future__ import annotations

import time
from datetime import date

INTERVALS = (1, 3, 7)   # days to the next recall after 0, 1, 2+ recall lands in a row
RECALL = 4              # most recall spots a session starts with


def _day(t: float) -> date:
    return date.fromtimestamp(t)


def blind_pass(r: dict) -> bool:
    if r.get("suspect") or r.get("retest") or r.get("shown"):
        return False
    counted = r.get("first") and r.get("landed") and (r.get("stage") or "aim") != "learn"
    return bool(counted or r.get("passed") and r.get("level") in ("blind", "test"))


def due(rows: list[dict], now: float) -> float | None:
    """One lineup's rows (any order): days overdue for recall (>= 0), None: not due."""
    last, k = None, 0
    for r in sorted(rows, key=lambda r: r.get("t") or 0):
        if r.get("recall") and r.get("first") and not r.get("shown"):
            last, k = (r.get("t"), min(k + 1, len(INTERVALS) - 1)) if r.get("landed") else (None, 0)
        elif blind_pass(r):
            last = r.get("t")
    if not last:
        return None
    over = (_day(now) - _day(last)).days - INTERVALS[k]
    return over if over >= 0 else None


def lap(pick: list[dict], each: dict[str, dict], rows: list[dict], now: float | None = None) -> list[dict]:
    """`pick` (plan()'s, in order) with the due lineups first; `each`: label -> a lineup plan() may serve."""
    now = time.time() if now is None else now
    by: dict[str, list[dict]] = {}
    for r in rows:
        by.setdefault(r["label"], []).append(r)
    have = {x["label"]: x for x in pick}
    over = sorted(((d, k) for k in have.keys() | each.keys() if (d := due(by.get(k, []), now)) is not None),
                  key=lambda t: (-t[0], t[1]))[:RECALL]
    first = [have.get(k) or each[k] for _, k in over]
    return [x | {"recall": True, "recall_n": [i + 1, len(first)]} for i, x in enumerate(first)] \
        + [x for x in pick if x["label"] not in {y["label"] for y in first}]


def score(first: list[dict]) -> dict:
    """`first`: the session's counted first throws: the recall lap's lands of its throws."""
    rc = [r for r in first if r.get("recall")]
    return {"review_landed": sum(bool(r.get("landed")) for r in rc), "review_of": len(rc)}


def stage(ss: list[dict]) -> list[dict]:
    """The self-test: its first spot is a recall spot, 1 of 1."""
    return [ss[0] | {"recall": True, "recall_n": [1, 1]}, *ss[1:]] if ss else ss


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's throw rows (with "landed"), in order."""
    rc = [r for r in rows if r.get("recall")]
    return [("the recall spot's first throw came first, blind, its row said recall, no other row did",
             bool(rc) and rows[0] is rc[0] and all(r.get("first") and r.get("view") == "blind" for r in rc)
             and len({r.get("spot") for r in rc}) == 1)]
