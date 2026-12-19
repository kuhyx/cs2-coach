"""The POV clip recorder steps aside before the coach starts his CS2 (coach.launch, before `-applaunch`).

Its headless CS2 (coach.roundclips) runs with SteamAppId=730, so Steam counts it as CS2 running and
refuses a second launch: "Game already running" (AppError_16 in Steam's console log). cs2procs.his()
leaves it out by design, so the coach took CS2 for closed and launched into Steam's refusal (kuhy,
2026-12-19 21:29, Molotov and HE lineups played ahead for 23 December: two taps, two "no_join").

clear(): SIGTERM to the job holding data/clips.lock (roundclips' _term unwinds through run_batch's
finally: SIGKILL its CS2, put back his userdata), SIGKILL any clip CS2 left once that job is gone
(or did not go), then wait until Steam has dropped it too. Bounded: after WAIT_S the launch goes on.
Only the clip CS2 (cs2procs.CLIP_MARK) and the lock's python job are ever signalled, never his game."""
from __future__ import annotations

import logging
import os
import re
import signal
import time

from coach import cliplock, cs2procs
from coach.paths import steam_root

WAIT_S = 15.0
POLL_S = 0.25
TAIL = 65536  # bytes of Steam's console log to read: its last game process lines

log = logging.getLogger(__name__)


def _job() -> int | None:
    """The recorder job's pid: the lock's holder, if it is a python process and not this one."""
    pid = cliplock.holder()
    if pid is None or pid == os.getpid():
        return None
    try:
        cmd = (cliplock.PROC / str(pid) / "cmdline").read_bytes()
    except OSError:
        return None
    return pid if b"python" in cmd else None


def _signal(pid: int, sig: int) -> None:
    try:
        os.kill(pid, sig)
    except OSError:
        pass  # gone meanwhile


def steam_counts_cs2() -> bool:
    """Steam's console log says an AppID 730 process is still up (its last added/removed line)."""
    root = steam_root()
    try:
        with (root / "logs" / "console_log.txt").open("rb") as f:  # type: ignore[operator]
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - TAIL))
            tail = f.read().decode(errors="replace")
    except (OSError, TypeError):
        return False
    last = re.findall(r"Game process (added|removed)\s*: AppID 730\b", tail)
    return bool(last) and last[-1] == "added"


def clear(wait: float = WAIT_S) -> bool:
    """No clip CS2 in Steam's way: True at once if none runs, else once it is gone (False: still
    there after `wait` s)."""
    job = _job()
    if not job and not cs2procs.clip():
        return True
    log.warning("clip recorder running (job %s, cs2 %s): stopping it for his CS2", job, cs2procs.clip())
    if job:
        _signal(job, signal.SIGTERM)
    end, killed = time.monotonic() + wait, False
    while True:
        left = cs2procs.clip()
        if not left and not steam_counts_cs2():
            return True
        if time.monotonic() >= end:
            log.warning("clip CS2 still in Steam's way after %.0f s: launching anyway", wait)
            return False
        if left and not killed and (not _job() or time.monotonic() >= end - wait / 2):
            for pid in left:
                _signal(int(pid), signal.SIGKILL)
            killed = True
        time.sleep(POLL_S)
