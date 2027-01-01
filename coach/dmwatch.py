"""The strip's watchdog (idea 1798639088-5): in session 1798639088 the DM strip stopped about 38 s in and
nothing started it again, so the rest of the DM ran without its line. A coach update killed that one
(coach.dmstripstart's own scope now keeps it out of the restart), but a strip can end otherwise too: its
X server restarting ends it with no traceback ("XIO: fatal IO error", 2026-12-30 15:24).

The coach (coach.gui, up whenever a DM is on the map: it gets the GSI posts) looks every EVERY_S: a DM
session on its map, CS2 running and nobody holding the strip's lock for DEAD_S launches it again, at most
MAX_RESTARTS times a session and GAP_S apart, so a strip that dies at once does not loop. coach.dmhint
is not the place: nothing polls the hint once the quota is met or the app is closed. The lock is looked
up in /proc/locks and never taken: a strip just starting would find it held and exit. Two strips never
run: the second one exits on that lock.

So the one strip lives on into the next DM, which the coach starts within seconds, and it has to begin
clean (fresh, review 1798640852: at 15:39:24 the old of two strips read "Last 5: 20 % moving" after the
last session's shots, the new one "Last 1: 0 %"). A missed poll or a scoring session is no new one.

strip_shots (first shots the strip showed, less those a death took back) and strip_restarts go into the
session's evidence (coach.history). The strip prints why it ends to its own log. A hung strip still
holds the lock and is not seen.

Light imports only: the strip runs on the system Python."""
from __future__ import annotations

import fcntl
import json
import os
import signal
import time
import traceback
from pathlib import Path

from coach import cs2ctl, dmconsole, dmstripstart
from coach.paths import ROOT

LOCK = ROOT / "data" / "dmstrip.lock"  # the strip holds it while it runs
STATE = ROOT / "data" / "dmwatch.json"  # the last watched session's shots and restarts
LOCKS = Path("/proc/locks")
EVERY_S = 5.0
DEAD_S = 5.0  # the lock free this long: two looks, so a strip being launched has taken it
GAP_S = 30.0  # between two restarts
MAX_RESTARTS = 5  # a session


def held() -> bool:
    """A process holds a flock on LOCK, as /proc/locks lists it (major:minor:inode). Looking takes
    nothing. Unreadable counts as held: no restart on a guess."""
    try:
        st = LOCK.stat()
    except OSError:
        return False  # no strip ever opened it
    key = f"{os.major(st.st_dev):02x}:{os.minor(st.st_dev):02x}:{st.st_ino}"
    try:
        rows = LOCKS.read_text().splitlines()
    except OSError:
        return True
    return any("FLOCK" in r and key in r.split() for r in rows)


def _state(started: float) -> dict:
    """The kept counts of the session `started`, zeros for another one."""
    try:
        s = json.loads(STATE.read_text())
    except (OSError, ValueError):
        s = None
    if not isinstance(s, dict) or s.get("started") != started:
        return {"started": started, "shots": 0, "restarts": []}
    return s


def _update(started: float, change) -> None:
    """`change(state)` written back, under a lock: the strip and the coach both write."""
    try:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        with STATE.with_suffix(".lock").open("w") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            s = _state(started)
            change(s)
            tmp = STATE.with_suffix(".tmp")
            tmp.write_text(json.dumps(s))
            tmp.replace(STATE)
    except OSError:
        pass  # a count is no reason to stop the strip


def shot(started: float | None, n: int = 1) -> None:
    """The strip showed `n` more first shots of the session `started` (below 0: taken back)."""
    if started and n:
        _update(started, lambda s: s.update(shots=s["shots"] + n))


def facts(started: float) -> dict:
    """The session's evidence."""
    s = _state(started)
    return {"strip_shots": s["shots"], "strip_restarts": len(s["restarts"])}


def wanted(practice) -> dict | None:
    """The session that should have a strip now: a DM, not scored, not older than the coach keeps one,
    the game's last post fresh and on its map, CS2 running. Else None."""
    a = practice._load_active()
    if not a or a.get("drill") != "dm" or a.get("stage") == "score" or time.time() - a.get("started", 0) > practice.MAX_SESSION:
        return None
    s = practice._samples()
    if not s or time.time() - s[-1]["t"] > practice.GSI_ALIVE or not practice._on_target(a, s[-1]):
        return None
    return a if cs2ctl.cs2_running() else None


def look(practice, free: list, now: float) -> None:
    """One look; `free` keeps since when the lock has been free ([] while held or no strip is wanted)."""
    a = wanted(practice)
    if not a or held():
        free.clear()
        return
    if not free:
        free.append(now)
    if now - free[0] < DEAD_S:
        return
    done = _state(a["started"])["restarts"]
    if len(done) >= MAX_RESTARTS:
        dmconsole.once(a, f"Strip gone again: restarted {MAX_RESTARTS} times this session, no more")
    elif not done or now - done[-1] >= GAP_S:
        _update(a["started"], lambda s: s["restarts"].append(now))
        dmconsole.once(a, f"Strip was gone: started again ({len(done) + 1} of {MAX_RESTARTS})")
        free.clear()
        dmstripstart.launch()


def run(practice) -> None:
    """look() every EVERY_S, for as long as the coach runs."""
    free: list = []
    while True:
        time.sleep(EVERY_S)
        try:
            look(practice, free, time.time())
        except Exception:  # noqa: BLE001 - the watch must keep running
            traceback.print_exc()


def fresh(st: dict, live, watch) -> None:
    """The strip's state when `st`'s "started" is another DM session than the last one seen: no first
    shots (dmlast.Live), none waiting for a death post (dmlate.Watch), no shot line, no slump run
    (coach.dmslump). His keys and the gun in his hands stay. The caller holds the lock on `live`."""
    if not (started := st.get("started")) or started == st.get("session"):
        return
    if st.get("session"):
        live.shots.clear()
        live.moved.clear()
        live.stop.clear()
        live.speed.clear()
        live.last = st["text"] = None
        watch.pending.clear()
        watch.died = None
        st.pop("shot_at", None)
        st.pop("slump", None)
    st["session"] = started


def say(text: str) -> None:
    """A line of the strip's own on his console (its stdout), with the time."""
    print(time.strftime("%H:%M:%S"), text, flush=True)


def _killed(num: int, _frame) -> None:
    say(f"Strip ends: {signal.Signals(num).name}")
    signal.signal(num, signal.SIG_DFL)
    os.kill(os.getpid(), num)  # end as the signal would have


def on_signals() -> None:
    """The strip says which signal ended it (SIGKILL cannot: the watchdog's line records that)."""
    for num in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(num, _killed)
