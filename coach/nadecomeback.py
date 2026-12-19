"""The lineups drill's comebacks in its self-test (NadeDrill Comeback.cs, review 1797683317: Mid Doors
from Suicide bounced off the scaffolding 4 of 4, its levels went blind, hints, hints, hints, never the
exact angles, and it never came back in the session).

BOUNCES_TO_LEARN "bounced" results in a row on a spot still on (a shown throw neither adds nor breaks
the run) put its next try on the exact angles: the view "learn", shown, counted nowhere. A spot that
leaves after 3 misses in a row comes back COMEBACK_AFTER spots later (or once no other spot is left):
learn (shown), hints, then one blind throw, every row "retest": true, "retest_why": "left_on_misses"
(a plain retest's "landed_with_marks"); only the blind one is a retest the score counts.
"""
from __future__ import annotations

BOUNCES_TO_LEARN, COMEBACK_AFTER = 2, 3   # the plugin's Tally.BouncesToLearn, ComebackAfter
LEFT = "left_on_misses"                   # Tally.LeftOnMisses
STEPS = [("learn", "learn", True), ("hints", "hints", False), ("retest", "blind", False)]   # level, view, shown


def bounced_learns(rows: list[dict]) -> list[tuple[bool, dict | None]]:
    """Each bounced run of BOUNCES_TO_LEARN on a spot still on: whether the row after it is on the
    exact angles (shown), and that row."""
    out, run = [], 0
    for i, r in enumerate(rows):
        if r.get("shown"):
            continue
        nxt = rows[i + 1] if i + 1 < len(rows) else None
        on = nxt is not None and nxt.get("label") == r.get("label") and bool(nxt.get("retest")) == bool(r.get("retest"))
        run = run + 1 if r.get("result") == "bounced" and on else 0
        if run >= BOUNCES_TO_LEARN and not r.get("retest"):
            out.append((nxt.get("view") == "learn" and bool(nxt.get("shown")) and nxt.get("level") == "learn", nxt))
            run = 0
    return out


def comebacks(rows: list[dict]) -> list[tuple[int, list[dict]]]:
    """(index of its first row, its rows): each run of rows "retest_why": LEFT on one lineup."""
    out: list[tuple[int, list[dict]]] = []
    for i, r in enumerate(rows):
        if r.get("retest_why") != LEFT:
            continue
        if out and out[-1][1][-1] is rows[i - 1] and rows[i - 1].get("label") == r.get("label"):
            out[-1][1].append(r)
        else:
            out.append((i, [r]))
    return out


def spaced(rows: list[dict], i: int) -> bool:
    """Rows[i] starts a comeback: COMEBACK_AFTER other spots since its lineup left, or no other spot
    was left (no plain row after it: the plugin's RetestWaitS once the lap ended)."""
    label = rows[i].get("label")
    plain = [j for j, r in enumerate(rows) if not r.get("retest")]
    last = max((j for j in plain if j < i and rows[j].get("label") == label), default=None)
    if last is None:
        return False
    others = {r.get("label") for r in rows[last + 1:i] if r.get("label") != label and not r.get("retest")}
    return len(others) >= COMEBACK_AFTER or not any(j > i for j in plain) and not rows[last].get("passed")


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's throw rows (with "landed"), in order."""
    learns, backs = bounced_learns(rows), comebacks(rows)
    whys = {r.get("retest_why") for r in rows if r.get("retest")} <= {LEFT, "landed_with_marks"}
    return [(f"{BOUNCES_TO_LEARN} bounced in a row on a spot: its next try was on the exact angles, shown",
             bool(learns) and all(ok for ok, _ in learns)),
            (f"a spot that left on misses came back {COMEBACK_AFTER} spots later: learn (shown), hints, a blind retest, "
             f"each retest_why {LEFT}",
             bool(backs) and whys and all(r.get("retest_why") is None for r in rows if not r.get("retest"))
             and all([(r.get("level"), r.get("view"), bool(r.get("shown"))) for r in rs] == STEPS and spaced(rows, i)
                     and all(r.get("retest") and not r.get("first") and not r.get("passed") for r in rs) for i, rs in backs))]
