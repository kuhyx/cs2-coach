"""Rule deathmatch: a click on the open scoreboard is no shot (idea 1798640852-2: at video 322 of
that session the scoreboard was open with the cursor on it, and his click there was a "moving" first
shot at 122 u/s on the strip and in the score).

Holding Tab alone leaves the mouse on the gun. The cursor comes with a right click while Tab is held,
and stays until Tab is let go. So the rule is exactly that: a mouse1 press after a right click in the
same Tab hold. Anything wider could leave out a real shot and flatter his moving share. In his DM
logs up to 12-30, 14 mouse1 presses came with Tab held, 13 of them after a right click. Of those 13,
9 were made alive: in the videos the ammo counter stayed put for 7, and the other 2 frames show a
black screen with no counter. The one without a right click was on the Esc menu's "leave match"
box, which this rule does not know. No press came within 100 ms of
Tab's release, so there is no rule for that.

Board is the one rule: coach.dmlast.Live asks it (the strip, which also hides while Tab is down, and
the score's replay, coach.dmshots), and mark() renames such presses in the click list
coach.dmdrill.judge counts, so they are no burst or follow-up and only coach.dmbursts' review line
counts them.
Light imports only: the strip runs on the system Python.
"""
from __future__ import annotations

from pathlib import Path

RIGHT = "3"       # the right mouse button, as coach.inputrec writes it
CODE = "board"    # mark()'s name for a mouse1 press on the scoreboard, in place of "1"
LEAD_S = 60.0     # of keys before the first click: Tab may have gone down before it


class Board:
    """Tab and the scoreboard's cursor, from his keys and buttons as they come."""

    def __init__(self) -> None:
        self.tab = False     # held: the scoreboard is open
        self.cursor = False  # and right-clicked: the mouse is a pointer, a click shoots nothing

    def feed(self, kind: str, code: str) -> None:
        if code == "Tab" and kind in ("k+", "k-"):
            self.tab, self.cursor = kind == "k+", False
        elif (kind, code) == ("b+", RIGHT) and self.tab:
            self.cursor = True


def mark(logs: list[Path], clicks: list[tuple[float, str, str]]) -> list[tuple[float, str, str]]:
    """`clicks` ((unix time, kind, code), from `logs`) with each mouse1 press on the scoreboard's cursor
    renamed to CODE: everything that counts presses looks for "1"."""
    if not clicks:
        return clicks
    from coach import inputs  # here: it pulls in Xlib, which the strip's Python has not
    board, hit = Board(), set()
    for t, kind, code in inputs.input_events(logs, min(c[0] for c in clicks) - LEAD_S, max(c[0] for c in clicks)):
        if (kind, code) == ("b+", "1") and board.cursor:
            hit.add(t)
        board.feed(kind, code)
    return [(t, kind, CODE if t in hit and (kind, code) == ("b+", "1") else code) for t, kind, code in clicks]
