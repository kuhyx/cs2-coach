"""A long day of one drill in blocks, each its own session of at most 15 minutes.

kuhy, 2026-12-29: every task in subtasks "NO LONGER than 15 minutes (it can be shorter)". BLOCK_MIN
caps every drill; a drill's own "block" (drills.json) can only make its blocks shorter. The day's
minutes stay what they are: blocks as even as they come (69 left: 14, 14, 14, 14, 13), each logged
on its own minutes; coach.refill starts the next one while the day has minutes left. The session
carries [block n, of total] (the lock's strip and the app show "block 1/4"). A real match cannot be
split, so it keeps its minutes. So does a drill with "whole": true in its JSON, spray (kuhy, 2026-12-30: "there
is no reason to split and reload the server in spray control maps if I have to spend 80 minutes playing").
"""
from __future__ import annotations

import math
from datetime import date

from coach import leadin, matchnoshow
from coach import today as plan

BLOCK_MIN = 15  # the most one session takes


def cut(d: dict, minutes: int, ahead: str | None) -> tuple[int, list[int] | None]:
    """(this session's minutes, [block n, of total] or None) for a session of drill `d` with the
    day's `minutes` left, on plan day `ahead` (None: today)."""
    if d["id"] == matchnoshow.MATCH or d.get("whole") or minutes <= 0:
        return minutes, None
    size = min(d.get("block") or BLOCK_MIN, BLOCK_MIN)
    left = math.ceil(minutes / size)  # blocks still to play, this one too
    day = date.fromisoformat(ahead) if ahead else date.today()
    it = next((i for i in plan.today(day)["items"] if i["drill"] == d["id"]), None)
    # a lead-in has no item of its own: its day is what is left of it and what it played
    full = it.get("full", minutes) if it else minutes + leadin.verified_min(d["id"], day.isoformat())
    total = max(left, math.ceil(full / size))
    return math.ceil(minutes / left), [total - left + 1, total] if total > 1 else None
