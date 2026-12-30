"""A GSI post is timed when it arrives, not when the coach is free (idea 1798639876-0).

coach.practice.live and _tick hold practice.LOCK while they work out the whole session's evidence, and on_gsi
stamped a post only once it had the lock, so a post that had to wait got a late time: deaths and gun changes
looked later than they were. Now the sample, and so its "t", is built before the lock (arrive). The samples wait
here and whoever holds the lock takes them oldest first (drain), so the session's file, last_gsi.json and
automatch stay in time order although each post has its own thread.

Each sample also gets:
- "wait": the seconds it waited before it was taken. The biggest is evidence "gsi_wait_s".
- "game_t": the post's provider.timestamp. Whole seconds, so it cannot time a shot; it only shows a post that
  reached the coach a second or more after the game stamped it, which "wait" cannot see.

This fixes the waiting post's own time only. The game holds its next post until this one is answered (Valve's
CS:GO GSI page; not measured on CS2), and coach.gui answers after on_gsi, so a long wait still delays the posts
behind it on the game's side.
"""
from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable

_PENDING: deque[dict] = deque()
_STAMP = threading.Lock()  # held only to stamp and queue, so the queue is in time order


def arrive(body: dict, sample: Callable[[], dict]) -> None:
    """Stamp this post now (`sample` sets "t") and queue it; never waits for the session's lock."""
    with _STAMP:
        _PENDING.append(sample() | {"game_t": (body.get("provider") or {}).get("timestamp")})


def drain(take: Callable[[dict], None]) -> None:
    """`take` every queued sample, oldest first. Call with the session's lock held."""
    while _PENDING:
        s = _PENDING.popleft()
        s["wait"] = round(time.time() - s["t"], 3)
        take(s)


def evidence(samples: list[dict]) -> dict:
    """The longest a post of the session waited; no key for samples from before this was stored."""
    waits = [s["wait"] for s in samples if "wait" in s]
    return {"gsi_wait_s": max(waits)} if waits else {}
