"""The lineups drill's comebacks in its self-test (NadeDrill Comeback.cs, review 1797683317: Mid Doors
from Suicide bounced off the scaffolding 4 of 4, its levels went blind, hints, hints, hints, never the
exact angles, and it never came back in the session).

BOUNCES_TO_LEARN "bounced" results in a row on a spot still on (a shown or knife-edge throw neither adds nor breaks
the run) put its next try on the exact angles: the view "learn", shown, counted nowhere. A spot that
leaves after 3 misses in a row comes back COMEBACK_AFTER spots later (or once no other spot is left):
learn (shown), hints, then one blind throw, every row "retest": true, "retest_why": "left_on_misses"
(a plain retest's "landed_with_marks"); only the blind one is a retest the score counts.
Once no other spot is left a comeback waits COMEBACK_WAIT_S at most, a plain retest RETEST_WAIT_S
(review 1797711069: 90 s with a knife, "no flash no marks no nothing"; Wait.cs: the nade in his hand,
the HUD's countdown), and the retest's first row says "wait_s", the seconds waited (else null).
"""
from __future__ import annotations

from itertools import groupby

BOUNCES_TO_LEARN, COMEBACK_AFTER = 2, 3   # the plugin's Tally.BouncesToLearn, ComebackAfter
LEFT = "left_on_misses"                   # Tally.LeftOnMisses
COMEBACK_WAIT_S, RETEST_WAIT_S = 10.0, 30.0   # Tally.ComebackWaitS, RetestWaitS
SLACK_S = 5.0   # NadeDrill PauseS 2.5 + PictureS 2 + a timer's tick: due_wait's margin
STEPS = [("learn", "learn", True), ("hints", "hints", False), ("retest", "blind", False)]   # level, view, shown


def bounced_learns(rows: list[dict]) -> list[tuple[bool, dict | None]]:
    """Each bounced run of BOUNCES_TO_LEARN on a spot still on: whether the row after it is on the
    exact angles (shown), and that row."""
    out, run = [], 0
    for i, r in enumerate(rows):
        if r.get("shown") or r.get("knife_edge") is True:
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


def steps(rs: list[dict]) -> list[tuple]:
    """A comeback's (level, view, shown) per rung: a learn throw repeated (learn_void, Tally.Void) is one."""
    return [k for k, _ in groupby((r.get("level"), r.get("view"), bool(r.get("shown"))) for r in rs)]


def cap(r: dict) -> float:
    return COMEBACK_WAIT_S if r.get("retest_why") == LEFT else RETEST_WAIT_S


def starts(rows: list[dict]) -> list[int]:
    """The retests' first rows (a comeback's learn row, a plain retest's one row)."""
    return [i for i, r in enumerate(rows) if r.get("retest")
            and not (i and rows[i - 1].get("retest") and rows[i - 1].get("label") == r.get("label"))]


def due_wait(rows: list[dict], i: int) -> bool:
    """Rows[i], a retest's first row taken once no other spot was left (waited: no plain row after it), not yet due
    by the spots in between, had to wait: under its cap less SLACK_S (the pause and picture after the row
    before it) passed from its queueing (its lineup's last plain row's "t") to the row before it. A row
    with no "t" had to wait (no wait_s there fails)."""
    label, plain = rows[i].get("label"), [j for j, r in enumerate(rows) if not r.get("retest")]
    last = max((j for j in plain if j < i and rows[j].get("label") == label), default=None)
    if last is None or rows[i].get("retest_why") == "wrong_call":   # a mixed-up lineup's turn is served at once (coach.nadewrongaim)
        return False
    visits = sum(1 for j in range(last + 1, i) if rows[j].get("label") != label and rows[j].get("label") != rows[j - 1].get("label"))
    if visits >= (COMEBACK_AFTER if rows[i].get("retest_why") == LEFT else 2):   # naderetest.RETEST_AFTER
        return False
    t0, t1 = rows[last].get("t"), rows[i - 1].get("t")
    return t0 is None or t1 is None or t1 - t0 < cap(rows[i]) - SLACK_S


def waited(rows: list[dict]) -> bool:
    """A retest came once no other spot was left; each one due to wait (due_wait) has its wait_s, and
    every wait_s is on a retest's first row, within its cap (a tick and a timer over). A retest already
    overdue when the lap ended is taken at once, no wait_s (e2e 2026-12-19: both comebacks overdue)."""
    first = starts(rows)
    end = [i for i in first if not any(not r.get("retest") for r in rows[i + 1:])]
    waits = [(i, r) for i, r in enumerate(rows) if r.get("wait_s") is not None]
    return bool(end) and all(rows[i].get("wait_s") is not None for i in end if due_wait(rows, i)) \
        and all(i in first and 0 < r["wait_s"] <= cap(r) + 1 for i, r in waits)


def wait_summary(rows: list[dict]) -> str:
    """The e2e log's count of the waits (its rows are gone after the run): "2 waited: 9.8 s, 28.1 s;
    0 overdue", overdue the retests taken at once once no other spot was left (no wait_s, not due)."""
    first = starts(rows)
    end = [i for i in first if not any(not r.get("retest") for r in rows[i + 1:])]
    secs = [r["wait_s"] for r in rows if r.get("wait_s") is not None]
    over = sum(1 for i in end if rows[i].get("wait_s") is None and not due_wait(rows, i))
    return f"{len(secs)} waited" + "".join(f"{':' if not k else ','} {s:.1f} s" for k, s in enumerate(secs)) + f"; {over} overdue"


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's throw rows (with "landed"), in order."""
    learns, backs = bounced_learns(rows), comebacks(rows)
    whys = {r.get("retest_why") for r in rows if r.get("retest")} <= {LEFT, "landed_with_marks", "lap", "edge", "wrong_call"}
    return [(f"{BOUNCES_TO_LEARN} bounced in a row on a spot: its next try was on the exact angles, shown",
             bool(learns) and all(ok for ok, _ in learns)),
            (f"a spot that left on misses came back {COMEBACK_AFTER} spots later: learn (shown), hints, a blind retest, "
             f"each retest_why {LEFT}",
             bool(backs) and whys and all(r.get("retest_why") is None for r in rows if not r.get("retest"))
             and all(steps(rs) == STEPS and spaced(rows, i)
                     and all(r.get("retest") and not r.get("first") and not r.get("passed") for r in rs) for i, rs in backs)),
            (f"no other spot left: a comeback waited {COMEBACK_WAIT_S:g} s at most, a retest {RETEST_WAIT_S:g} s, "
             f"wait_s on its first row only ({wait_summary(rows)})", waited(rows))]
