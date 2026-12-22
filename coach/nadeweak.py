"""A lineup that never lands centred comes back in every lap (review 1797769308: Jungle landed 4 of
4 on the edge, always 1.5 to 3.5° low, left on edge_out unpassed and got no rep in the 4 laps,
while Market Window, landed centred, was lapped 4 times).

The NadeDrill plugin (Weak.cs): a lineup of the session whose row said "edge_out", or that had
EDGES or more edge landings ("grade": "edge") with none centred, is weak until its last two throws
both burst centred (a tagged self-flash lineup's only with his turn, coach.nadeturn); then it is
healed and laps as a passed one. Each lap serves the weak ones first, each a counted first throw
("weak": true, "first": true, "retest": false, "promoted": false, "retest_why": "lap", no stage
move) with "weak_fix": the fix of the mean [dpitch, dyaw] of its edge landings (coach.nadeedge.fix),
else its last edge text. That fix is the HUD's one sentence before the throw ("BLIND: aim 2.3°
HIGHER"); the lap's weak lineups go to his console.
"""
from __future__ import annotations

import re

from coach import nadeedge

EDGES = 3   # Weak.cs WeakEdges: edge landings with none centred


class Run:
    """A lineup's throws of the session (Weak.cs WeakRun)."""

    def __init__(self) -> None:
        self.flagged = self.last = self.before = False
        self.edges = self.centred = self.n = 0
        self.p = self.y = 0.0
        self.edge: str | None = None

    def add(self, r: dict) -> None:
        grade = r.get("grade")
        if grade == "edge":
            self.edges += 1
            if all(isinstance(r.get(k), (int, float)) for k in nadeedge.AXES):
                self.p, self.y, self.n = self.p + r["dpitch"], self.y + r["dyaw"], self.n + 1
            self.edge = r["edge"] if isinstance(r.get("edge"), str) else self.edge
        self.centred += grade == "centred"
        ok = grade == "centred" and (r.get("turn_away") is not True or r.get("turned") is True)
        self.before, self.last = self.last, ok
        self.flagged |= r.get("edge_out") is True or (self.edges >= EDGES and self.centred == 0)

    @property
    def healed(self) -> bool:
        return self.last and self.before

    @property
    def fix(self) -> str | None:
        return (nadeedge.fix((self.p / self.n, self.y / self.n)) if self.n else None) or self.edge


def runs(rows: list[dict]) -> dict[str, Run]:
    """WeakRead: the throws of `rows` (one session's) by label, the shown ones left out."""
    out: dict[str, Run] = {}
    for r in rows:
        if isinstance(r.get("label"), str) and "landed" in r and r.get("shown") is not True:
            out.setdefault(r["label"], Run()).add(r)
    return out


def lapped(rows: list[dict], passed: set) -> set[str]:
    """The flagged lineups of `rows` the lap adds to the passed ones (weak and healed alike)."""
    return {k for k, v in runs(rows).items() if v.flagged and k not in passed}


def weak(rows: list[dict], passed: set) -> dict[str, str | None]:
    """WeakFirst's weak lineups of `rows` (not passed, not healed) and their fixes."""
    return {k: v.fix for k, v in runs(rows).items() if v.flagged and not v.healed and k not in passed}


def flagged(rows: list[dict]) -> set[str]:
    """Every lineup of `rows` flagged at some point."""
    return {k for k, v in runs(rows).items() if v.flagged}


def counted(r: dict) -> bool:
    """A weak lap rep as the plugin writes it: a counted first throw, no retest, no promotion, no pass."""
    return bool(r.get("weak") and r.get("first") and not r.get("retest") and not r.get("promoted") and not r.get("passed")
                and not r.get("shown") and r.get("level") == "retest" and r.get("retest_why") == "lap")


def _same(a: object, b: object) -> bool:
    """Two fixes alike, the number within its last digit's rounding (C# rounds a tie away from zero)."""
    if a == b:
        return True
    num = re.compile(r"\d+\.\d")
    if not (isinstance(a, str) and isinstance(b, str)) or num.sub("#", a) != num.sub("#", b):
        return False
    return all(abs(float(x) - float(y)) < 0.11 for x, y in zip(num.findall(a), num.findall(b)))


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's rows: every lap but the last holds each weak lineup of the rows before it,
    and every weak lap rep is one of those, counted, with its fix; no row outside a lap is weak."""
    from coach import nadespare   # nadespare imports this module
    laps = [i for i, r in enumerate(reps) if r.get("event") == "lap"]
    ok = any(r.get("weak") for r in reps) and not any(r.get("weak") for r in reps[:laps[0] if laps else None])
    for a, b in zip(laps, [*laps[1:], len(reps)]):
        passed = {r.get("label") for r in reps[:a] if r.get("passed")}
        due = weak(reps[:a], passed)
        lap = [r for r in reps[a + 1:b] if "landed" in r and r.get("retest_why") == nadespare.LAP]
        ok &= all(counted(r) and _same(r.get("weak_fix"), due[r["label"]]) if r.get("label") in due else not r.get("weak")
                  for r in lap)
        ok &= b == len(reps) or set(due) <= {r.get("label") for r in lap}
    return [("a lineup left on the edge (edge_out, or 3 edge landings and none centred) comes back in every lap as a counted "
             "first throw with its fix (weak_fix) until 2 centred landings in a row", ok)]
