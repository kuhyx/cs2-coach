"""The lineups drill's knife-edge misses (NadeDrill Knife.cs; review 1797863474: Under Balcony molotov
took 21 of his 76 throws, three blind misses only 0.2 to 0.45° off the book's angles were 214, 329 and
192 u off, one told "height OK · side OK", and each sent him back to the marks).

A plain miss or bounce, not shown, not a retest, aim within DEG of the book's angles on both axes, feet within
FEET u of the spot, nothing else in its why and the mouse on its angle, of a lineup that landed this
session from an aim within DEG, says "BOUNCED 214", moves no rung of the ladder and is no first throw
(its row's "first" false, "knife_edge" true). The Nth of a lineup in a session, near misses from before its first
landing counted too (coach.nadeknifeback), tags it "fragile";
coach.nadefragile gives it the verdict "swap" (his feet were on the spot), so the review lists it and
the next plan serves another way to the same landing. Every row logs "aim_01", its aim to 0.01°.
"""
from __future__ import annotations

import math

DEG, FEET, N = 0.5, 2.0, 2   # the plugin's Knife.Deg, Knife.Feet, Knife.N


def aim(r: dict) -> tuple[float, float] | None:
    """The row's aim to 0.01° ("aim_01"), else to 0.1° (dpitch, dyaw; rows before Knife.cs)."""
    a = r.get("aim_01")
    a = a if isinstance(a, list) and len(a) == 2 else [r.get("dpitch"), r.get("dyaw")]
    return (a[0], a[1]) if all(isinstance(x, (int, float)) for x in a) else None


def near(a: tuple[float, float] | None) -> bool:
    """Knife.Near: within DEG of the book's angles on both axes."""
    return a is not None and abs(a[0]) <= DEG and abs(a[1]) <= DEG


def feet(r: dict) -> float | None:
    """Units his feet sat off the spot ("stand_off"); None: not logged."""
    s = r.get("stand_off")
    return math.hypot(s[0], s[1]) if isinstance(s, list) and len(s) == 2 else None


def count(rows: list[dict]) -> int:
    """Knife-edge misses among `rows`."""
    return sum(r.get("knife_edge") is True for r in rows)


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's throw rows, in order. Each knife-edge row was one by the rule, held its
    rung (the lineup's next row on the same level) and was no first throw; at most N a lineup a session on one mark (a moved one, coach.nadeproven, starts afresh, proven)."""
    proven: set[tuple] = set()
    n: dict[tuple, int] = {}
    ok = True
    for i, r in enumerate(rows):
        key = (r.get("session"), r.get("label"), r.get("aim_ref") == "own")
        if r.get("knife_edge") is True:
            n[key] = n.get(key, 0) + 1
            nxt = next((x for x in rows[i + 1:] if (x.get("session"), x.get("label")) == key[:2]), None)
            ok = ok and key in proven and r.get("result") in ("missed", "bounced") and not r.get("shown") and not r.get("retest") \
                and near(aim(r)) and (off := feet(r)) is not None and off <= FEET + 0.05 and not r.get("why") and r.get("first") is False \
                and n[key] <= N and (nxt is None or nxt.get("level") == r.get("level"))
        if r.get("landed") is True and r.get("shown") is False and near(aim(r)):
            proven.add(key)
        if r.get("proven") is True:
            proven.add((*key[:2], True))
    thrown = [r for r in rows if r.get("dpitch") is not None]
    return [("every row replayed the knife-edge rule on Under Balcony's numbers right (knife_rule_ok)",
             bool(rows) and all(r.get("knife_rule_ok") is True for r in rows)),
            ("every aimed row logged its aim to 0.01° (aim_01)", bool(rows) and all(
                isinstance(a := r.get("aim_01"), list) and abs(a[0] - r["dpitch"]) <= 0.051 and abs(a[1] - r["dyaw"]) <= 0.051 for r in thrown)),
            (f"every knife-edge miss ({count(rows)}) was one by the rule, held its rung and was no first throw", ok)]
