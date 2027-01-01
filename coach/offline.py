"""A server drill he never got into: its offline console version instead, so the session still plays.

Review 1797519256 (pick 1797519256-3): the peeks server was up, CS2 ignored its join links and
the session gave him nothing to play. The drill promises "an offline map with your peek cfg"
when the server is missing (drills.json "where"; the console fallback a start already takes when
the server never comes up). Order: coach.rejoin first restarts CS2 into the server (at 45 s, or
90 s after a cold start, twice): a fresh CS2 takes the join, and the replayed duels are the drill.
Once both restarts are spent and the last one is still off the map after rejoin.RESTART_S, the
coach stops the server and restarts CS2 onto the console version (launch.target(server=False),
e.g. `map de_mirage` + cs2coach_peeks_de_mirage): no join link involved, so a CS2 that ignores
them still gets there. The session carries on there, scored as on the no-server fallback
(CS2's own log: gamelog, first shots from the key log); "offline_t" in its evidence says when.
Not while the plugin sees him in (he is loading), and only once per session.
"""
from __future__ import annotations

import logging
import time
from collections.abc import Callable

from coach import cs2ctl, launch, peekserver, recording, rejoin, serverdrills

log = logging.getLogger(__name__)


def due(a: dict, ev: dict, now: float) -> bool:
    """Both restarts spent, the last one RESTART_S ago, still off the map and not in."""
    if not a.get("server") or a.get("ready_t") is None or a.get("how") not in rejoin.HOWS or ev.get("seen_map"):
        return False
    if a.get("offline_t") or a.get("rejoins", 0) < rejoin.TRIES or serverdrills.joined(a["drill"], a["server"]):
        return False
    return now - max(a["ready_t"], a["started"], a.get("rejoin_t") or 0) >= rejoin.RESTART_S


def if_stuck(a: dict, ev: dict, drill: Callable[[str], dict], save: Callable[[dict], None]) -> bool:
    """Move the session to its console version if `due`; True if it tried (`save` keeps it)."""
    now = time.time()
    if not due(a, ev, now):
        return False
    a["offline_t"] = now
    save(a)  # once: a refused target or launch is not retried every tick
    log.warning("not on the %s server %.0f s after %d restarts: its offline version instead",
                a["drill"], now - a["ready_t"], a.get("rejoins", 0))
    rejoin.stop_joins()
    try:
        t = launch.target(drill(a["drill"]), server=False)
    except launch.PracticeError as e:
        log.warning("no offline version of %s: %s", a["drill"], e.code)
        return True
    peekserver.stop()  # its demo ends: menu only, not kept (recording.kept)
    cs2ctl.set_session_cfg(t["exec"])  # before the launch: the map load runs it
    cs2ctl.quit_cs2()  # a CS2 that ignored the join links: a fresh one, the map on its command line
    try:
        how = launch.launch(t)
    except launch.PracticeError:
        how = "failed"  # CS2 would not close: the session is left as it is
    a |= {k: t[k] for k in ("map", "id", "mode", "modes", "exec", "cmd")} \
        | {"server": None, "how": how, "start_sid": a["server"], "start_how": a["how"]}
    save(a)
    recording.start()  # a server drill's video waits for its first rep, which never came
    return True
