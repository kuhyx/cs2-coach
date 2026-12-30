"""Five smokes a session, the same five until each has landed blind (review 1798458821: he wrote that
there is "too much context switching on smoke lineups"; the plan had 12 spots, he got 11 lineups and
5 retests in 16.8 minutes, 15 changes of spot, and two lineups he passed failed their retests by
408 and 386 u).

coach.nadeplan.plan() gives a real session of the smokes drill pick() in place of its 12 spots; the
flashes and the mixed "nades" drill keep theirs. SPOTS lineups, NEW of them never thrown (more only
while he knows fewer than SPOTS - NEW on the map, or where a set brings one):

- held(): the lineups of today's last session that left one open come again, all of them, the open
  ones first. Open: its last blind test of the day (a throw from memory, a retest; not on the marks,
  not at "learn") missed, or it had none (settled()). One plan() cannot serve any more drops out.
  What he did not reach of a set that came with one under way comes again with it.
- The free places: the lineups due for recall (coach.naderecall), those under way, the new one, the
  mastered ones, then those that landed today. A lineup brings the others thrown from its spot
  (coach.nadesets), whole or not at all; one that landed today brings no new ones.
- order(): the recall lap first, then on to the nearest standing spot each time, a set together.

Minutes left over go to blind laps of the five (NadeDrill Spare.cs, "spares" empty); only laps that
cannot count any more (Preview.cs) bring one lineup, the next one: extra().
"""
from __future__ import annotations

import math
import time
from datetime import date

from coach import naderecall

SPOTS = 5
NEW = 1
WHY = "same_five"   # the body's "spares_why": no word of NadeDrill NoSpare.cs, so the blind laps go on


def smokes(ss: list[dict]) -> bool:
    """The smokes drill's spots: every book lineup a smoke."""
    book = [s for s in ss if s.get("source") == "book"]
    return bool(book) and all(s.get("nade") == "smokegrenade" for s in book)


def today(rows: list[dict], now: float) -> list[dict]:
    """The throws of `now`'s day, oldest first."""
    day = date.fromtimestamp(now)
    return sorted((r for r in rows if "landed" in r and date.fromtimestamp(r.get("t") or 0) == day), key=lambda r: r["t"])


def settled(day: list[dict]) -> set[str]:
    """The lineups whose last blind test in `day` landed; one with a suspect target too (its throws
    count for nothing, coach.nadesuspect: it would hold the five for good), and one dropped as a
    knife-edge lineup (coach.nadebad)."""
    last = {}
    for r in day:
        void = r.get("suspect") or r.get("dropped")
        if void or not r.get("shown") and (r.get("retest") or r.get("first") and (r.get("stage") or "aim") != "learn"):
            last[r["label"]] = bool(void or r["landed"])
    return {k for k, ok in last.items() if ok}


def held(day: list[dict], each: dict[str, dict], sat: set[str]) -> list[str]:
    """The lineups to serve again: the last session's in `day` with one not in `sat`, the open first."""
    by: dict[str | None, dict[str, None]] = {}
    for r in day:
        if r["label"] in each:
            by.setdefault(r.get("session"), {})[r["label"]] = None
    ks = next((ks for ks in reversed(by.values()) if ks.keys() - sat), {})
    return sorted(ks, key=lambda k: k in sat)[:SPOTS]


def _siblings(x: dict) -> list[str]:
    return [o["label"] for o in (x.get("set") or {}).get("siblings", [])]


def _fill(got: list[dict], queue: list[dict], each: dict[str, dict]) -> None:
    """`queue`'s lineups into `got`'s free places, each with its set's others in `each`; a set that
    does not fit waits, of one larger than a session come SPOTS."""
    for x in queue:
        have = {y["label"] for y in got}
        g = [x, *(each[k] for k in _siblings(x) if k in each and k not in have)][:SPOTS]
        if x["label"] not in have and len(got) + len(g) <= SPOTS:
            got += g


def _walk(xs: list[dict], at: dict | None) -> list[dict]:
    """`xs` from `at` on (None: from its first), the nearest standing spot next, a set together."""
    def far(x: dict) -> tuple[bool, float]:
        a, b = (at or {}).get("pos"), x.get("pos")
        return x["label"] not in _siblings(at or {}), math.dist(a, b) if isinstance(a, list) and isinstance(b, list) else math.inf
    rest, out = list(xs), []
    while rest:
        at = min(rest, key=far) if at else rest[0]
        rest.remove(at)
        out.append(at)
    return out


def order(pick: list[dict]) -> list[dict]:
    """The recall lap (coach.naderecall.lap() put it first), then the others, each by _walk()."""
    first = _walk([x for x in pick if x.get("recall")], None)
    first = [x | {"recall_n": [i, len(first)]} for i, x in enumerate(first, 1)]
    return first + _walk([x for x in pick if not x.get("recall")], first[-1] if first else None)


def pick(going: list[dict], new: list[dict], done: list[dict], each: dict[str, dict], rows: list[dict],
         now: float | None = None) -> list[dict]:
    """A session's five of plan()'s lineups under way, never thrown and mastered, each in its order
    (`each`: label -> any of them); `now`: the session's start (None: this moment)."""
    now = time.time() if now is None else now
    day = today(rows, now)
    sat = settled(day)
    known = {x["label"]: x for x in going + done}
    got = [each[k] for k in held(day, each, sat)]
    old = {r["label"] for r in rows if (r.get("t") or 0) < day[0]["t"]} if day else set()
    for x in [x for x in got if x["label"] in old]:   # it came with its set: those he did not get to
        have = {y["label"] for y in got}
        got += [each[k] for k in _siblings(x) if k in each and k not in have][:SPOTS - len(got)]
    due = [known[x["label"]] for x in naderecall.lap([], known, rows, now)]
    _fill(got, [x for x in due + going if x["label"] not in sat], each)
    have = {x["label"] for x in got}
    free = max(NEW, SPOTS - len(known)) - sum(x["plan"] == "new" for x in got)
    got += [x for x in new if x["label"] not in have][:max(0, min(free, SPOTS - len(got)))]
    _fill(got, [x for x in done if x["label"] not in sat], each)
    _fill(got, [x for x in going + done if x["label"] in sat], known)
    return order(naderecall.lap(got, {}, rows, now))


def extra(sp: list[dict], pv: list[dict]) -> tuple[list[dict], list[dict], str]:
    """coach.nadespare.extra()'s (spares, previews, why) for the five: no spares, and one preview:
    the next lineup of the unlocked technique, else of the next one."""
    return [], (sp or pv)[:NEW], WHY
