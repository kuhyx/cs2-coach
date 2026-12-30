"""When the clip recorder (coach.roundclips) steps aside and when it waits.

It steps aside for his CS2, a drill session and a drill start in flight: Steam refuses a drill's -applaunch
("Game already running") while the clip CS2 holds app 730, so a start must never meet it (2026-12-19: four
drill launches refused). And it waits for a quiet machine before a pass: the clip CS2 runs niced to 19 and its
main thread is the limit (about 4 cores), so a gradle build or a test server beside it makes it drop frames
(2026-12-19: 10 of 21 clips came out jumpy, even at 1x, while an Android build and a test server ran)."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from coach import cs2procs, practice
from coach.clipio import Io, Yield

PROC, LOCKS = Path("/proc"), Path("/proc/locks")
CALM = 0.5  # busy share of all CPUs (over SPAN s) up to which a pass starts
SPAN, CALM_POLL, CALM_WAIT = 2.0, 15.0, 600.0


def starting() -> bool:
    """A drill start is in flight: data/starting.lock is held (practice.start, read from the kernel's lock
    table: taking the lock to look could make his own start answer busy), or a coach.launch runs."""
    try:
        ino = (practice.DATA / "starting.lock").stat().st_ino
        if any(f":{ino} " in line for line in LOCKS.read_text().splitlines()):
            return True
    except OSError:
        pass
    for d in PROC.glob("[0-9]*"):
        try:
            if b"coach.launch" in (d / "cmdline").read_bytes():
                return True
        except OSError:
            pass
    return False


SHORT = {"his CS2 is running": "CS2", "a drill session is active": "Drill", "a drill is starting": "Drill"}


def short(why: str) -> str:
    """`why` as the app shows it (the log keeps the sentence)."""
    return SHORT.get(why, why)


def refuse() -> str:
    if cs2procs.his():
        return "his CS2 is running"
    if practice.ACTIVE.exists():
        return "a drill session is active"
    if starting():
        return "a drill is starting"
    return ""


def _cpu(io: Io) -> tuple[int, int]:
    try:
        v = [int(x) for x in (io.proc / "stat").read_text().split("\n")[0].split()[1:]]
    except (OSError, ValueError):
        return 0, 0
    return v[3] + v[4], sum(v)  # idle + iowait, all


def busy(io: Io, span: float = SPAN) -> float:
    """The share of all CPUs busy over `span` s (0 when /proc/stat is unreadable)."""
    (i0, t0), _ = _cpu(io), io.sleep(span)
    i1, t1 = _cpu(io)
    return 1 - (i1 - i0) / (t1 - t0) if t1 > t0 else 0.0


def calm(io: Io, say: Callable = print) -> None:
    """Wait up to CALM_WAIT s for a quiet machine (he starts something: Yield), then go anyway."""
    end = io.now() + CALM_WAIT
    while busy(io) > CALM:
        if why := refuse():
            raise Yield(why)
        if io.now() >= end:
            say("clips: the machine stayed busy, recording anyway")
            return
        io.sleep(CALM_POLL)
