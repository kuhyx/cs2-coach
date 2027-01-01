"""Abort means stop, also for what the coach started outside its own process.

kuhy, 2026-12-30: "the cs2 coach STUBBORNLY KEEPS ON TRYING to launch cs2 and the server even though I
clicked ABORT already". The session was gone 6 s after its start, but the detached join (coach.launch
--join) sent its link 5 more times, each one a CS2 start by Steam, and he had to kill it. An abort while the
server still booted was worse: the stopped server read as "would not come up", so CS2 got the console version.

Now a session's end stops the joins (coach.practice._save_active), a start in flight sees the abort's stamp
(`check`, across processes: the lock starts drills through the CLI), and his own Abort closes the CS2 the
coach opened for that drill while it is still loading or in its menu (`opened`, `close`). A CS2 that was up
before stays, and so does one he is on a map in.
"""
from __future__ import annotations

import threading
import time

from coach import cs2ctl, peekserver
from coach.launch import PracticeError
from coach.paths import ROOT

STAMP = ROOT / "data" / "aborted"  # when he last aborted
STARTING = ROOT / "data" / "starting.lock"  # written by each start (coach.launch.one_start)
OPENING_S = 60.0  # s Steam may take to bring up the CS2 it was asked for


def note(his: bool = False) -> None:
    """Stamp an abort: when, and whose (`his` click, else the lock's)."""
    STAMP.parent.mkdir(exist_ok=True)
    STAMP.write_text(f"{time.time()!r} {'him' if his else 'lock'}")


def _stamp() -> tuple[float, str | None]:
    """The last abort: when and whose ("him", "lock"); (0.0, None): none."""
    try:
        at, *who = STAMP.read_text().split()
        return float(at), who[0] if who else None
    except (OSError, ValueError):
        return 0.0, None


def ended_by(since: float) -> str | None:
    """Who aborted the session begun at `since`; None: no abort ended it."""
    at, who = _stamp()
    return who if at >= since else None


def check(since: float) -> None:
    """Refuse to go on with a start begun at `since` that was aborted meanwhile."""
    if _stamp()[0] >= since:
        peekserver.stop()
        raise PracticeError("aborted")


def _started_after(t: float) -> bool:
    try:
        return STARTING.stat().st_mtime > t
    except OSError:
        return False


def _close(started: float, aborted: float, poll: float = 0.5) -> bool:
    """Close CS2, waiting for the one Steam is still opening; not once he started another drill."""
    while not cs2ctl.cs2_running():
        if time.time() >= started + OPENING_S:
            return False
        time.sleep(poll)
        if _started_after(aborted):
            return False
    return cs2ctl.quit_cs2()


def aborted(since: float) -> bool:
    """Whether a session was aborted at or after `since`."""
    try:
        return float(STAMP.read_text().split()[0]) >= since
    except (OSError, ValueError, IndexError):
        return False


def opened(a: dict | None, samples: list[dict]) -> bool:
    """Whether the coach started CS2 for session `a` and he was on no map in it yet (its GSI samples)."""
    return bool(a) and a.get("how") == "launched" and not any(s.get("map") for s in samples)


def close(a: dict) -> threading.Thread:
    """Close the CS2 opened for session `a`, off the click's thread: Steam may still be opening it (the wait counts
    from its last ask, "asked_t" of coach.rejoin)."""
    started = a.get("asked_t") or a["started"]
    t = threading.Thread(target=_close, args=(started, time.time()), daemon=True)
    t.start()
    return t
