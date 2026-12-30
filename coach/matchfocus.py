"""A ▶ match session he left for other apps before its map (review 1797685834: a Premier match
session ran 1832 s, seen_map false; from t=381.5 s to 1754.8 s every frame showed another app, a
study app and Jotform, while the clock and the recorder ran on, and it ended "dropped").

While a ▶ match (not an auto one: that one opens on the map) has not seen its map, each tick
(coach.practice._tick) asks whether CS2's window is in front (coach.dmaway.front, unknown: in
front). Past the launch (BOOT_S, CS2 may still be starting):

  off focus AWAY_S (60 s)   a desktop notification, "Match session: CS2 isn't in front" / "Queue
                            or end it", once each time he is away.
  off focus END_S (5 min)   the session ends as "left_cs2" (coach.history keeps it, with
                            "off_focus_s": all its seconds off focus).

Not his attempt: it pays nothing (no map seen, so never countable: coach.session_end.credit,
history.played), coach.review does not count it as a failed session (review._short), and the
plan's gate streaks only read logged sessions (coach.today.gate_passed).

Its state lives in the session itself: "away_t" (off focus since), "away_told" (the stretch already
told), "off_focus_s" (the stretches he came back from, then all of them).
"""
from __future__ import annotations

import logging
import time

from coach import dmaway, dmblock

log = logging.getLogger(__name__)

BOOT_S = 90       # s after ▶: CS2 may still be starting, its window not up yet
AWAY_S = 60       # s off focus: the notification
END_S = 5 * 60    # s off focus in one stretch: the session ends as left_cs2
HEAD, BODY = "Match session: CS2 isn't in front", "Queue or end it"


def applies(a: dict, ev: dict) -> bool:
    """A ▶ match session still waiting for its map."""
    return a.get("drill") == "match" and not a.get("auto") and a.get("stage") != "score" and not ev.get("seen_map")


def close(a: dict, ev: dict, now: float | None = None) -> bool:
    """Each tick: the nudge, or the end once off focus END_S. True: the session ended."""
    now = now or time.time()
    if not applies(a, ev) or now - a["started"] < BOOT_S:
        return False
    from coach import practice as P
    if dmaway.front():
        if a.get("away_t"):  # back: the stretch counts, the next one starts from zero
            a["off_focus_s"], a["away_t"] = round(a.get("off_focus_s", 0) + now - a["away_t"], 1), None
            P._save_active(a)
        return False
    if not a.get("away_t"):
        a["away_t"] = now
        P._save_active(a)
    off = now - a["away_t"]
    if off >= END_S:
        a["off_focus_s"], a["away_t"] = round(a.get("off_focus_s", 0) + off, 1), None
        P._save_active(a)
        log.info("match session: CS2 not in front for %.0f s before the map, ends as left_cs2", off)
        P._save_active(None, "left_cs2")
        return True
    if off >= AWAY_S and a.get("away_told") != a["away_t"]:
        a["away_told"] = a["away_t"]
        P._save_active(a)
        dmblock._send(HEAD, BODY)
    return False
