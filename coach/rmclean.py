"""Two clean sprays on one setting: the app's one line names the button to shoot (idea 1798651269-3).

Review 1798651269: 28 sprays on one setting (20 clean), then 21 on the next (12 clean): 49 of 76 sprays on two
settings. The first clean spray clears the rung and the line names the next one, but he sprayed on; a rung clears
once per setting (coach.rmladder.walk), so every clean spray after it moves nothing. So after CLEAN clean sprays
(misses between them don't matter) the line says what to do on the map's board, "Clean: shoot dot 2.", until his next
shot at it: the same sign that lets a spray clear again (R.arms).

A new gun or bullet time starts the count again. "set 75%", not "shoot": the board has + and - for it, no
75% button. Only up: with the rung's bullet time below his (practice above it, a rung read wrong) the rung's own line
stays, and with another gun in hand too, it names the gun. "Stuck" (coach.rmstall) comes first (coach.rmnow.LINES).
"""
from __future__ import annotations

from coach import rmladder as R

CLEAN = 2  # clean sprays on one setting: the first cleared its rung, the second can't
# What each of R.STEPS changes from the one before it.
BUTTON = (None, "shoot impacts off", "shoot dot 2", "shoot dot 1", "shoot mode 2", "shoot mode 1")


def leave(rs: list[dict], cur: str | None, cl: dict[str, int]) -> str | None:
    """coach.rmladder.walk's rows, the ladder's gun and the rungs cleared after them: what to do on the board now."""
    n, on = 0, (None, None)
    for row in rs:
        if R.arms(row):
            n = 0
        if row["of"] < R.TAP or row["gun"] is None or row["bt"] is None or row.get("real"):
            continue
        if (row["gun"], row["bt"]) != on:
            n, on = 0, (row["gun"], row["bt"])
        n += row["clean"]
    if cur is None or on[0] != cur or n < CLEAN:
        return None
    _, _, bt, step = R.rung(R.at(cur, cl[cur]))
    if bt == on[1]:
        return BUTTON[step]
    return f"set {bt}%" if bt > on[1] else None


def line(lg: dict) -> str | None:
    """The app's one big line until he shoots the board (None: the rung's own line)."""
    return f"Clean: {lg['leave']}." if lg.get("leave") else None
