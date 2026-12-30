"""Near-perfect misses from before a lineup's first landing count as knife-edge too (NadeDrill KnifeBack.cs,
review 1798457114: Cart From CT Apts missed at 0.47/0.33, 0.07/0.23 and -0.22/0.21° off the book, 270, 212 and
212 u off, before it landed at -0.01/0.13°; none was tagged, because coach.nadeknife asks for an earlier landing).

Log takes one lineup's rows of a session in order. Its first landing from an aim within nadeknife.DEG of the mark
makes the plain misses before it from as near, feet on the spot and nothing else in their why, knife-edge after
the fact: "knife_before" on that row (0: none). With the ones that held the ladder ("knife_edge"), nadeknife.N
tag the lineup "fragile", as nadefragile.N misses in his landed range do. Before the plan swaps it, safer():
SAFE_MIN or more centred landings within SAFE_SPREAD of the group's first, each SAFE_DEG or more off the mark,
no miss within SAFE_SPREAD of their mean: the mark moves there (coach.nadeproven has the other move, FAR_DEG).

Only throws he aimed himself count: on the exact angles the drill tilted his body with the view, so his eye and
the nade's start sat off the spot (idea 1798457114-0). That tilt could outlast the placing, so a mark moves only
on landings whose row says his body stood upright ("placed"'s "body", idea 0's field, within BODY_DEG); a row
without it still counts for the tag. Without a safer aim a clean split moves it too (coach.nadesplit). A moved mark starts a fresh log, its angle proven; "safe_off" ([dpitch,
dyaw] off the book) is on every row while it holds, and coach.nadefragile hands it to the next plan.
"""
from __future__ import annotations

import math
from typing import NamedTuple

from coach import nadeknife, nadeproven, nadesplit

SAFE_MIN, SAFE_SPREAD, SAFE_DEG, BODY_DEG = 2, 0.3, 0.4, 1.0   # KnifeLog.SafeMin, SafeSpread, SafeDeg, BodyDeg


def placed(r: dict) -> bool:
    """He was put on the exact angles: the throw says nothing about the aim."""
    return r.get("shown") is True or r.get("drift") is not None


def upright(r: dict) -> bool:
    """The row says his body stood upright: proof for a moved mark."""
    b = p.get("body") if isinstance(p := r.get("placed"), dict) else None
    return isinstance(b, (int, float)) and abs(b) <= BODY_DEG


def plain(r: dict) -> bool:
    """A near-perfect plain miss: coach.nadeknife's rule without the earlier landing."""
    f = nadeknife.feet(r)
    return (r.get("result") == "missed" and not any(r.get(k) is True for k in ("retest", "promoted", "knife_edge"))
            and nadeknife.near(nadeknife.aim(r)) and f is not None and f <= nadeknife.FEET and r.get("why") == "")


class Log:
    """KnifeLog: a lineup's rows of one session, in order."""

    def __init__(self) -> None:
        self.own: bool | None = None   # the rows' frame: his own mark (None: no row yet)
        self.inr = 0                   # misses in his landed range
        self.clear(False)

    def clear(self, known: bool) -> None:
        self.before, self.held, self.back, self.known = 0, 0, 0, known
        self.land: list[tuple[float, float]] = []
        self.cent: list[tuple[float, float]] = []
        self.sure: list[tuple[float, float]] = []   # centred, his body upright
        self.miss: list[tuple[float, float]] = []
        self.up: list[tuple[float, float]] = []    # upright: every landing
        self.off: list[tuple[float, float]] = []   # ... and the plain misses and bounces

    def moved(self) -> None:
        """The mark moved: a fresh log in its frame, the angle landed."""
        self.clear(True)
        self.own, self.inr = True, 0

    def add(self, r: dict) -> int:
        """The lineup's next row; its "knife_before": the misses its landing makes knife-edge."""
        own = r.get("aim_ref") == "own"
        if own != self.own or r.get("own_pic") is True:
            self.clear(False)
        self.own = own
        self.held += r.get("knife_edge") is True
        a = nadeknife.aim(r)
        return 0 if a is None or placed(r) or r.get("rush") is True else self._aimed(r, a)

    def _aimed(self, r: dict, a: tuple[float, float]) -> int:
        from coach import nadefragile   # it imports this module
        res = r.get("result")
        rng = nadefragile._range(self.cent, self.land)
        self.inr += bool(res == "missed" and r.get("aim_in_range") is True and rng and nadefragile.inside(rng, a))
        if res in ("missed", "bounced"):
            self.miss.append(a)
        if upright(r):
            nadesplit.add(self.up, self.off, r, a)
        if res == "landed":
            self.land.append(a)
            if r.get("grade") == "centred":
                self.cent.append(a)
                self.sure += [a] if upright(r) else []
        if self.known:
            return 0
        self.before += plain(r)
        if res != "landed" or not nadeknife.near(a):
            return 0
        self.known, self.back = True, self.before
        return self.back

    @property
    def edge(self) -> int:
        """Its knife-edge misses, on the mark as it is now."""
        return self.held + self.back

    @property
    def fragile(self) -> bool:
        from coach import nadefragile
        return self.edge >= nadeknife.N or self.inr >= nadefragile.N

    def safer(self) -> list[float] | None:
        """A knife-edge lineup's safer aim, its mean [dpitch, dyaw] off the mark; None: none."""
        if self.edge < nadeknife.N:
            return None
        m = nadeproven.centre([c for c in self.sure if math.hypot(*c) >= SAFE_DEG], SAFE_MIN, SAFE_SPREAD, SAFE_DEG)
        return None if m is None or any(nadeproven.within(x, m, SAFE_SPREAD) for x in self.miss) else m


class Step(NamedTuple):
    """What the rule says on one row."""
    before: int = 0                    # "knife_before"
    fragile: bool = False              # "fragile"
    edge: int = 0                      # its lineup's knife-edge misses so far, on the mark as it is now
    move: list[float] | None = None    # the mark moves here ("proven"), [dpitch, dyaw] off the book
    safe: bool = False                 # ... to a safer aim ("safe_off")


def replay(rows: list[dict]) -> list[Step]:
    """Per row (results.jsonl's, in order), Proved's: the row joins its lineup's log, then the one move a session."""
    logs: dict[tuple, Log] = {}
    his: set[tuple] = set()   # lineups off the book's angles: they move no more
    out = []
    for r in rows:
        key = (r.get("session"), r.get("label"))
        if key[1] is None:
            out.append(Step())
            continue
        log = logs.setdefault(key, Log())
        back = log.add(r)
        if r.get("aim_ref") == "own" or r.get("own_pic") is True:
            his.add(key)
        far = None if key in his else nadeproven.centre(log.sure)
        m = None if key in his else far or log.safer() or nadesplit.split(log)
        if m or r.get("proven") is True:
            log.moved()
            his.add(key)
        out.append(Step(back, log.fragile, log.edge, m, bool(m) and far is None))
    return out


def _is(off: object, m: list[float] | None) -> bool:
    """A row's "safe_off" is `m`, to its 0.01°."""
    return isinstance(off, list) and m is not None and len(off) == 2 and nadeproven.within(off, m, 0.0051)


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's throw rows, in order."""
    want = replay(rows)
    return [("every row replayed the rule on Cart From CT Apts' and Banana's throws right (knife_back_ok)",
             bool(rows) and all(r.get("knife_back_ok") is True for r in rows)),
            (f"a lineup's first landing named the near-perfect misses before it (knife_before; {sum(w.before for w in want)}), "
             "a mark moved to a safer aim was the rule's (safe_off)",
             all(r.get("knife_before") == w.before and (not w.safe or _is(r.get("safe_off"), w.move)) for r, w in zip(rows, want)))]
