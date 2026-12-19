"""The POV clip recorder's lock: data/clips.lock holds the pid of the job that runs its headless CS2.

While it is held by a live process, the coach's GSI receiver (coach.gui /api/gsi) drops every post:
the clip CS2 loads the same gamestate_integration_cs2coach.cfg from cfg/ as his game, and on
2026-12-19 its demo playback opened two fake match sessions (history 1797696083, 1797697278).
The recorder never starts while his own CS2 runs (coach.cs2procs) and stops if he starts one."""
from __future__ import annotations

import os
from pathlib import Path

from coach.paths import main_root

LOCK = main_root() / "data" / "clips.lock"
PROC = Path("/proc")


def holder() -> int | None:
    """The live pid holding the lock, else None (no file, junk, or a dead job's leftover)."""
    try:
        pid = int(LOCK.read_text().strip())
    except (OSError, ValueError):
        return None
    return pid if (PROC / str(pid)).is_dir() else None


def recording() -> bool:
    return holder() is not None


def take() -> bool:
    """Take the lock for this process; False if another live job has it."""
    if recording():
        return False
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    tmp = LOCK.with_suffix(".tmp")
    tmp.write_text(str(os.getpid()))
    tmp.replace(LOCK)
    return holder() == os.getpid()


def drop() -> None:
    if holder() == os.getpid():
        LOCK.unlink(missing_ok=True)
