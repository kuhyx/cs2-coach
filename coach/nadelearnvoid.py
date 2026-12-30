"""A learn throw with the wrong click or a moved mouse is no learned picture (NadeDrill LearnVoid.cs,
review 1797711069: spot 4, CT A Car Bottom, click "left": the exact-angles throw was a right click with
32.2° of yaw drift, it landed 16 u off by luck, then the first blind throw missed by 823 u).

A shown throw (the exact angles) whose click is not the lineup's, or whose "drift" is past DRIFT_DEG in
either axis, flashes "WRONG: RIGHT click / mouse moved 32°" + "again, left click, hands off the mouse"
and logs "learn_void": true on its row. It is thrown again: the next row is the same lineup, the same
level, shown, the same "first" (no try used, no level moved), at most MAX_VOIDS times in a row, the one
after that goes on as it is (a lineup whose click is wrong in its file must not trap him). The self-test
throws a jumpthrow lineup with a right click, a left-click lineup's, so its learn throws are void.
coach.nadeplan.stage counts none of them toward the learn landings. A void only for its drift that
landed centred is his own picture once repeated (coach.nadeownpic): that repeat is drifted, no void.
A jump on a lineup with none, or his feet off the spot, voids it too (coach.nadestill, checked here).
What follows a shown throw that is not repeated: coach.nadeshown, checked here too.
"""
from __future__ import annotations

from coach import nadeshown, nadestill

MAX_VOIDS = 2      # the plugin's Tally.MaxVoids: repeats in a row
DRIFT_DEG = 5.0    # NadeDrill.VoidDeg


def drifted(r: dict) -> bool:
    return any(abs(d) > DRIFT_DEG for d in r.get("drift") or [])


def repeated(rows: list[dict]) -> bool:
    """Each void row, but the one after MAX_VOIDS before it on the lineup, is followed by the same
    lineup's shown learn throw on the same level, with the same "first" and "retest"."""
    run = 0
    for i, r in enumerate(rows):
        if not r.get("learn_void"):
            run = 0
            continue
        run += 1
        if run > MAX_VOIDS:   # this one went on (Tally.Void): the count starts again
            run = 0
            continue
        nxt = rows[i + 1] if i + 1 < len(rows) else {}
        if not (nxt.get("label") == r.get("label") and nxt.get("shown") and nxt.get("view") == "learn"
                and all(nxt.get(k) == r.get(k) for k in ("level", "first", "retest"))):
            return False
    return True


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's throw rows (with "landed"), in order."""
    void = [r for r in rows if r.get("learn_void")]
    return [(f"a learn throw with the wrong click or past {DRIFT_DEG:g}° of drift was void and thrown again, "
             f"on the same level and try, at most {MAX_VOIDS} times in a row ({len(void)} void)",
             bool(void) and all(r.get("shown") and (r.get("click") is not None or drifted(r) or r.get("void_why")) for r in void)
             and not any(r.get("learn_void") for r in rows if not r.get("shown")) and repeated(rows)
             and not any(drifted(r) for r in rows if r.get("shown") and not r.get("learn_void") and not r.get("own_pic"))),
            *nadestill.checks(rows), *nadeshown.checks(rows)]
