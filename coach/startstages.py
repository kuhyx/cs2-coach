"""Where a server drill's start got to (review 1798830540: two starts ended "no_join" with rejoins 0,
and nothing in the row said whether CS2 never started, had no window, or ignored the join link; the
links sent went to the journal only). Kept for every server drill, so normal start times are known:

  "how"         "launched" (the coach asked Steam for CS2) or "steam" (CS2 was up)
  "cs2_up_t"    CS2's process first seen      "window_t"     its window first found
  "links_sent"  join links given to Steam     "last_link_t"  the last of them
  "ended_by"    "him" or "lock": whose abort ended it (coach.aborting); None: no abort
  "ended_why", "ended_idle_s", "cut_while_playing": with "lock" only (coach.aborting)

A stage is null when never reached; all four are absent when no join was watched (the console version).
A restart into the server (coach.rejoin) adds to the links and keeps the first times. The join runs in
a process of its own (coach.launch --join), so the stages go to FILE, keyed by the server session id,
and coach.history.record reads them back.
"""
from __future__ import annotations

import fcntl
import json
import logging
import threading
import time
from collections.abc import Callable

from coach import cs2ctl
from coach.paths import ROOT

FILE = ROOT / "data" / "start_stages.json"
STAGES = ("cs2_up_t", "window_t", "links_sent", "last_link_t")
KEYS = ("how", *STAGES, "ended_by", "ended_why", "ended_idle_s", "cut_while_playing")  # in coach.history.KEEP
POLL_S = 1.0
WATCH_S = 240.0  # coach.launch._connect_when_up's own limit for CS2 to come up
log = logging.getLogger(__name__)


def _read() -> dict:
    try:
        r = json.loads(FILE.read_text())
    except (OSError, json.JSONDecodeError):
        return {}
    return r if isinstance(r, dict) else {}


def stages(sid: str | None) -> dict:
    """Session `sid`'s stages so far ({}: none watched)."""
    r = _read()
    return {k: r.get(k) for k in STAGES} if sid and r.get("sid") == sid else {}


def _update(sid: str, change: Callable[[dict], None] = lambda r: None) -> None:
    """`change` session `sid`'s record (a new session starts an empty one). Never raises: a start
    must not fail over its record."""
    try:
        FILE.parent.mkdir(parents=True, exist_ok=True)
        with FILE.with_suffix(".lock").open("w") as lock:  # the join's two threads, and the coach
            fcntl.flock(lock, fcntl.LOCK_EX)
            r = _read()
            if r.get("sid") != sid:
                r = {"sid": sid, "cs2_up_t": None, "window_t": None, "links_sent": 0, "last_link_t": None}
            change(r)
            tmp = FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(r))
            tmp.replace(FILE)
    except OSError:
        log.warning("cannot write %s", FILE, exc_info=True)


def _first(sid: str, key: str) -> None:
    """Stage `key` reached: its first time only."""
    def once(r: dict) -> None:
        if r[key] is None:
            r[key] = round(time.time(), 1)
    _update(sid, once)


def _session(drill: str) -> str | None:
    from coach import serverdrills  # late: it imports coach.history, which imports this module
    return serverdrills.ready_session(drill)


def link(drill: str | None) -> None:
    """One more join link given to Steam for `drill`'s server session."""
    if not drill or not (sid := _session(drill)):
        return

    def one(r: dict) -> None:
        r["links_sent"], r["last_link_t"] = r["links_sent"] + 1, round(time.time(), 1)
    _update(sid, one)


def watch(drill: str) -> threading.Thread | None:
    """In the join's process: note when CS2's process and window first show, beside the join, until
    the window is there. None: no server session to note for."""
    if not (sid := _session(drill)):
        return None
    _update(sid)  # from here a null stage means "never seen", not "not looked"
    t = threading.Thread(target=_watch, args=(sid,), daemon=True)
    t.start()
    return t


def _watch(sid: str) -> None:
    end, up = time.time() + WATCH_S, False
    while time.time() < end:
        win = cs2ctl.cs2_window(visible=False)  # on a workspace not shown too
        if not up and (win or cs2ctl.cs2_running()):
            up = True
            _first(sid, "cs2_up_t")
        if win:
            _first(sid, "window_t")
            return
        time.sleep(POLL_S)


def facts(a: dict) -> dict:
    """The server drill session `a`'s start, for its history line ("start_sid", "start_how": as it
    started, once coach.offline moved it off its server)."""
    from coach import aborting  # late: aborting imports coach.launch, which imports this module
    return {"how": a.get("start_how") or a.get("how")} | aborting.facts(a.get("started") or 0) \
        | stages(a.get("start_sid") or a.get("server"))
