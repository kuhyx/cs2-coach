"""No hints (idea 1798878101-0; kuhy: "the hint is fucking useless drop it completley"): the marks where the
fight was, their HUD sentence and "a hinted win does not count" are gone from plugins/PeekReplay, so every head-first
or one-shot win counts, after any number of losses. LOSSES: the results that make a loss in a row (Model.cs
Progress.Lost: 2 turn a spot's varied timing off, coach.peekjitter).
"""
from __future__ import annotations

from coach import peekfollow, peekmiss, peekstopcheck

LOSSES = ("lost", "spray_miss", *peekfollow.LOSSES, "moved_burst", peekmiss.STAYED, "nade_unused", "no_util", "wrong_target", "peeked_with_nade", peekstopcheck.MOVING_AGAIN)
GONE = "no rep showed a hint: no row says one"


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    return [(GONE, bool(reps) and all("result" in r and "hint" not in r and "hint_said" not in r for r in reps))]
