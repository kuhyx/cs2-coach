"""What a drill's start is waiting for, as one sentence for the app (idea 1798830540-2).

Review 1798830540: two trade starts were aborted at 71 and 54 s. While a drill loads the app showed
four ticks, 0 / 13 min and a clock; nothing said that the coach restarts CS2 by itself
(coach.rejoin). Until he is on the map, the live session the app gets carries "wait": what is
starting, and in how many seconds the coach restarts CS2 if that does not change. The app shows it
in place of the ticks; nothing goes to the in-game HUD.

The seconds come from asking the coach's own restart rules when they will first say yes
(coach.rejoin.due, coach.offline.due, practice's hotkey switch), so a changed rule changes the
sentence with it. A rule is asked about what is known now: rejoin's earlier restart of a CS2 that
ignores the join links counts once the second link has gone out, so the number drops then. From
the due second on the sentence is "Restarting CS2" (a server drill's restart follows within
rejoin.START_TICK_S, a hotkey switch's within rejoin.TICK_S).
"""
from __future__ import annotations

import time

from coach import offline, practice, rejoin

HORIZON_S = 300  # s ahead the rules are asked: each is due well before


def _switch_due(a: dict, ev: dict, now: float) -> bool:
    """practice._relaunch_if_stuck's rule: a hotkey switch that did not land."""
    return (a.get("how") == "hotkey" and not ev.get("seen_map")
            and now - max(a["started"], a.get("offline_t") or 0) >= practice.SWITCH_GRACE)


RULES = (rejoin.due, offline.due, _switch_due)  # each, once due, stays due


def restart_in(a: dict, ev: dict, now: float) -> int | None:
    """Seconds until the coach restarts CS2 by itself (0: due now); None: it will not."""
    def due(s: int) -> bool:
        return any(rule(a, ev, now + s) for rule in RULES)

    if not due(HORIZON_S):
        return None
    lo, hi = -1, HORIZON_S  # hi: due, lo: not (yet)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (lo, mid) if due(mid) else (mid, hi)
    return hi


def stage(a: dict, ev: dict, now: float) -> str:
    """What is going on, as far as the session shows it."""
    restarted = max(a.get("rejoin_t") or 0, a.get("offline_t") or 0)
    cold = restarted or a.get("how") in ("launched", "relaunched")
    # CS2 posts its state (GSI) from the menu on; right after a restart the last post is the closed CS2's
    if not ev.get("cs2") or cold and not (ev.get("gsi") and now - restarted >= practice.GSI_ALIVE):
        return "CS2 is starting"
    if a["drill"] == practice.MATCH["id"]:
        return "Waiting for your match"  # he queues it himself
    if not ev.get("joined") and (a.get("server") or a.get("mode") == "deathmatch"):
        return "Joining the server"
    return "Loading the map"


def live(a: dict | None) -> dict | None:
    """The live session with "wait" while it starts (unchanged once he has been on the map)."""
    ev = (a or {}).get("evidence") or {}
    if not a or a.get("stage") != "run" or ev.get("seen_map") or not (s := practice._load_active()):
        return a
    now = time.time()
    n = restart_in(s, ev, now)
    if n == 0:
        return a | {"wait": "Restarting CS2"}
    return a | {"wait": stage(s, ev, now) + (f", auto-restart in {n} s" if n else "")}
