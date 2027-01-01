"""A server drill whose connect did not land: restart CS2 into the server, at most twice.

Review 1797519256: the peeks server was up 7 s before the session, the join link went out 6 times
(coach.launch._join), CS2 never left its menu, and the whole session was lost ("dropped" after
102 s, seen_map false). Sending the link again does not help a CS2 that ignores it, so once
seen_map is still false REJOIN_S after the server was ready (CS2 was up: how "steam"), or
RESTART_S after CS2 had to start (how "launched", or after a restart), the coach closes CS2 and
starts it again into the server (coach.launch.launch_server: a fresh CS2, then the join). Not
while the plugin sees him in (he is loading). After TRIES restarts it leaves the session alone;
if it ends off the map, history names why (no_join, quit_before_map) and "rejoins" says how
many restarts it took. Other launches (the bot e2e's "e2e", hotkey drills: practice's
_relaunch_if_stuck) are not touched.

Review 1798830540: a flat 90 s was longer than he waited (aborts at 54-71 s). So a CS2 the coach
launched, still running with its window up WINDOW_S and LINKS join links unanswered (coach.startstages),
is restarted then; RESTART_S stays the outer limit, and alone counts after a restart (the stages keep
the first window). Of 28 cold starts that joined 12-18..12-30, 27 were in within 21 s of CS2's process,
one after 77 s. No CS2 process ASK_S after Steam was asked: it is asked once more, per launch or restart
(never for a CS2 that was up and is gone: he closed it). Nothing once the session is aborted. Until he
is on the server the coach ticks every START_TICK_S, not TICK_S, so the limits act on time.
"""
from __future__ import annotations

import logging
import subprocess
import time
from collections.abc import Callable

from coach import aborting, cs2ctl, launch, serverdrills, startstages
from coach.launch import ask_steam  # a name of its own here: tests/conftest.py stubs it

REJOIN_S = 45.0    # s after the server was ready (CS2 already up): still not on the map, restart
RESTART_S = 90.0   # s after CS2 had to start (cold launch, or our restart): it boots first
TRIES = 2          # restarts per session, then the session is left as it is
WINDOW_S = 50.0    # s a launched CS2's window has been up, with
LINKS = 2          # this many join links unanswered: restart without waiting for RESTART_S
ASK_S = 45.0       # s after Steam was asked with no CS2 process: ask once more
TICK_S = 15.0      # s between the coach's upkeep rounds (coach.gui)
START_TICK_S = 3.0  # the same while a server drill's start has not reached its server
HOWS = ("steam", "launched")  # coach.launch.launch_server's ways in
log = logging.getLogger(__name__)


def upkeep_s(a: dict | None) -> float:
    """How long the coach sleeps before its next upkeep round."""
    starting = a and a.get("server") and a.get("how") in HOWS and not a.get("joined_t")
    return START_TICK_S if starting else TICK_S


def _waiting(a: dict, ev: dict) -> bool:
    """A server drill session of a start of ours, its server up, off its map, not aborted, not in."""
    return bool(a.get("server") and a.get("ready_t") is not None and a.get("how") in HOWS and not ev.get("seen_map")
                and not aborting.aborted(a["started"]) and not serverdrills.joined(a["drill"], a["server"]))


def _ignores(a: dict, now: float) -> bool:
    """Its window up WINDOW_S and LINKS join links unanswered (a later link goes only after an unanswered one)."""
    s = startstages.stages(a["server"])
    window = s.get("window_t")
    return window is not None and now - window >= WINDOW_S and (s.get("links_sent") or 0) >= LINKS


def due(a: dict, ev: dict, now: float) -> bool:
    """A server drill session off its map long enough after its server was ready, and not in."""
    n = a.get("rejoins", 0)
    if n >= TRIES or not _waiting(a, ev):
        return False
    since = max(a["ready_t"], a["started"], a.get("rejoin_t") or 0)
    if a["how"] == "steam" and not n:
        return now - since >= REJOIN_S
    return now - since >= RESTART_S or bool(not n and ev.get("cs2") and _ignores(a, now))


def ask_due(a: dict, ev: dict, now: float) -> bool:
    """No CS2 process ASK_S after Steam was asked for one, and none seen since: ask once more."""
    cold = a.get("how") == "launched" or bool(a.get("rejoins"))
    asked = max(a["started"], a.get("rejoin_t") or 0)
    return cold and not (a.get("cs2_seen") or a.get("asked_again") or ev.get("cs2")) \
        and now - asked >= ASK_S and _waiting(a, ev)


def if_stuck(a: dict, ev: dict, save: Callable[[dict], None]) -> bool:
    """Restart CS2 into the server if `due`, or ask Steam for it again if `ask_due`; True if it did
    (`save` keeps the count first)."""
    now = time.time()
    if ev.get("cs2") and not a.get("cs2_seen") and a.get("server") and not aborting.aborted(a["started"]):
        a["cs2_seen"] = True
        save(a)
    if not due(a, ev, now):  # a due restart asks Steam itself
        if not ask_due(a, ev, now):
            return False
        a["asked_again"], a["asked_t"] = True, now
        save(a)
        log.warning("no CS2 process %.0f s after Steam was asked for it: asking once more", ASK_S)
        ask_steam(a["drill"])
        return True
    a |= {"rejoins": a.get("rejoins", 0) + 1, "rejoin_t": now, "asked_t": now, "cs2_seen": False, "asked_again": False}
    save(a)
    log.warning("not on the %s map %.0f s after its server was ready: restart %d of CS2 into it",
                a["drill"], now - a["ready_t"], a["rejoins"])
    stop_joins()
    cs2ctl.quit_cs2()  # if CS2 will not close, launch_server sends the link to it again
    if not aborting.aborted(a["started"]):  # he may have aborted while it closed
        launch.launch_server({"server": a["drill"]})
    return True


def stop_joins() -> None:
    """End the last join's link loop (coach.launch --join): its links would hit the new CS2."""
    subprocess.run(["pkill", "-f", "coach.launch --join"], check=False)
