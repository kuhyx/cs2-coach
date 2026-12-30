"""The DM queue started again when it died with the desktop (idea 1798640852-1): in session 1798640852
the PC rebooted 97 s after Start, data/dmqueue.json stayed "trying", and he was on a map 401 s after
Start. The coach brought the strip back (coach.dmstripstart.resume), nothing brought the queue back.

The coach (coach.gui) looks every EVERY_S, from its start on: a running DM session whose queue says
"trying", has not renewed its time for STALE_S and whose process is gone (pid and start time,
coach.dmqueue.born; a live one that hangs is left alone) gets coach.dmqueue.start() again.

It clicks in his CS2, so a missed restart is far better than one in a match. All of these must hold:
CS2 runs, the last GSI post is fresh and names no map (its menu; silence is not one), the session never
showed a Deathmatch map, and the queue died at most DIED_S ago (hours later CS2 is open for something
else). The queue itself asks on_map() for any map of the session before every click. At most
MAX_RESTARTS a session and GAP_S apart, as the strip's watch (coach.dmwatch). The queue between a
block's maps (coach.dmblock) is not covered.

queue_restarts and first_map_s (seconds from Start to the first DM sample) go into the session's
evidence (coach.history)."""
from __future__ import annotations

import json
import time
import traceback
from pathlib import Path

from coach import cs2ctl, dmconsole, dmqueue
from coach.paths import ROOT

STATE = ROOT / "data" / "dmrequeue.json"  # the last restarted session's restart times
EVERY_S = 5.0
STALE_S = 15.0  # the queue renews its time every dmqueue.BEAT_S
DIED_S = 900.0  # died longer ago than this: left alone
GAP_S = 30.0  # between two restarts
MAX_RESTARTS = 5  # a session


def dead(started: float) -> bool:
    """The queue of the session `started` says "trying" and its process is gone. Not one written
    without a pid, and nothing that cannot be read: no restart on a guess."""
    s = dmqueue.saved()
    try:
        if dmqueue.state(started) != "trying" or time.time() - s["t"] <= STALE_S or s["born"] is None:
            return False
        return dmqueue.born(int(s["pid"])) != s["born"]
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return False


def restarts(started: float) -> list[float]:
    """When the queue of the session `started` was started again."""
    try:
        s = json.loads(STATE.read_text())
        return list(s["restarts"]) if s["started"] == started else []
    except (OSError, ValueError, KeyError, TypeError):
        return []


def since(started: float) -> float:
    """When the session's queue last started (coach.dmhint's "No DM yet" counts from it)."""
    return (restarts(started) or [started])[-1]


def in_menu() -> bool:
    """CS2 says it is in its menu now: the last GSI post is fresh and names no map."""
    try:
        smp = json.loads(dmqueue.LAST.read_text())
        return not smp["map"] and time.time() - smp["t"] <= dmqueue.GSI_FRESH
    except (OSError, ValueError, KeyError, TypeError):
        return False


def _dm_maps(samples: list[dict]) -> list[float]:
    return [s["t"] for s in samples if s.get("map") and s.get("mode") == "deathmatch"]


def wanted(practice) -> dict | None:
    """The session whose queue should be started again now, else None."""
    a = practice._load_active()
    if not a or a.get("drill") != "dm" or a.get("stage") == "score" or time.time() - a.get("started", 0) > practice.MAX_SESSION:
        return None
    started = a["started"]
    if not dead(started) or time.time() - dmqueue.saved()["t"] > DIED_S or _dm_maps(practice._samples()):
        return None
    if not in_menu() or dmqueue.in_dm() or dmqueue.on_map(started):
        return None
    return a if cs2ctl.cs2_running() else None


def look(practice, now: float) -> None:
    """One look: restart the queue if wanted() and the bounds allow. The restart is written before
    the queue starts, so one that cannot be counted does not happen."""
    if not (a := wanted(practice)):
        return
    done = restarts(a["started"])
    if len(done) >= MAX_RESTARTS:
        dmconsole.once(a, f"Queue gone again: restarted {MAX_RESTARTS} times this session, no more")
    elif not done or now - done[-1] >= GAP_S:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        tmp = STATE.with_suffix(".tmp")
        tmp.write_text(json.dumps({"started": a["started"], "restarts": [*done, now]}))
        tmp.replace(STATE)
        dmconsole.once(a, f"Queue was gone: started again ({len(done) + 1} of {MAX_RESTARTS})")
        dmqueue.start(a["started"], disconnect=False, again=True)


def run(practice) -> None:
    """look() every EVERY_S, for as long as the coach runs."""
    while True:
        time.sleep(EVERY_S)
        try:
            look(practice, time.time())
        except Exception:  # noqa: BLE001 - the watch must keep running
            traceback.print_exc()


def facts(started: float | None, samples: Path) -> dict:
    """The session's evidence; `samples`: its GSI samples, one JSON a line."""
    out: dict = {"queue_restarts": len(restarts(started))}
    try:
        rows = [json.loads(ln) for ln in samples.read_text().splitlines()]
        if first := _dm_maps(rows):
            out["first_map_s"] = round(first[0] - started)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass  # no samples, no time to the map
    return out
