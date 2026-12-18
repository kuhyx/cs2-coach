"""A long day of one drill in blocks, each its own session (drills.json "block": its most minutes).

Review 1797596495: the plan gave peeks 80 minutes, a drill of 10; he stopped at 11 active minutes
and that session could never pass on time. A drill with a "block" plays its day in blocks of at
most that many minutes, as even as they come (69 left, blocks of 20: 18, 17, 17, 17), each logged
on its own minutes; coach.refill starts the next one while the day has minutes left. The session
carries [block n, of total] (the lock's strip and the app show "block 1/4").
"""
from __future__ import annotations

import math
from datetime import date

from coach import today as plan


def cut(d: dict, minutes: int, ahead: str | None) -> tuple[int, list[int] | None]:
    """(this session's minutes, [block n, of total] or None) for a session of drill `d` with the
    day's `minutes` left, on plan day `ahead` (None: today)."""
    size = d.get("block")
    if not size or minutes <= 0:
        return minutes, None
    left = math.ceil(minutes / size)  # blocks still to play, this one too
    day = date.fromisoformat(ahead) if ahead else date.today()
    it = next((i for i in plan.today(day)["items"] if i["drill"] == d["id"]), None)
    total = max(left, math.ceil((it or {}).get("full", minutes) / size))
    return math.ceil(minutes / left), [total - left + 1, total] if total > 1 else None
