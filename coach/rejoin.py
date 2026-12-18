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
"""
from __future__ import annotations

import logging
import subprocess
import time
from collections.abc import Callable

from coach import cs2ctl, launch, serverdrills

REJOIN_S = 45.0    # s after the server was ready (CS2 already up): still not on the map, restart
RESTART_S = 90.0   # s after CS2 had to start (cold launch, or our restart): it boots first
TRIES = 2          # restarts per session, then the session is left as it is
HOWS = ("steam", "launched")  # coach.launch.launch_server's ways in
log = logging.getLogger(__name__)


def due(a: dict, ev: dict, now: float) -> bool:
    """A server drill session off its map long enough after its server was ready, and not in."""
    if not a.get("server") or a.get("ready_t") is None or a.get("how") not in HOWS or ev.get("seen_map"):
        return False
    n = a.get("rejoins", 0)
    if n >= TRIES or serverdrills.joined(a["drill"], a["server"]):
        return False
    since = max(a["ready_t"], a["started"], a.get("rejoin_t") or 0)
    return now - since >= (REJOIN_S if a["how"] == "steam" and not n else RESTART_S)


def if_stuck(a: dict, ev: dict, save: Callable[[dict], None]) -> bool:
    """Restart CS2 into the server if `due`; True if it did (`save` keeps the count first)."""
    now = time.time()
    if not due(a, ev, now):
        return False
    a["rejoins"], a["rejoin_t"] = a.get("rejoins", 0) + 1, now
    save(a)
    log.warning("not on the %s map %.0f s after its server was ready: restart %d of CS2 into it",
                a["drill"], now - a["ready_t"], a["rejoins"])
    stop_joins()
    cs2ctl.quit_cs2()  # if CS2 will not close, launch_server sends the link to it again
    launch.launch_server({"server": a["drill"]})
    return True


def stop_joins() -> None:
    """End the last join's link loop (coach.launch --join): its links would hit the new CS2."""
    subprocess.run(["pkill", "-f", "coach.launch --join"], check=False)
