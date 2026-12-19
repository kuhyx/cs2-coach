"""A ▶ match session's queue: nudged, read off the screen and timed out (review 1797685834: a
Premier match session ran 1832 s with seen_map false; at t=76 s and t=229 s CS2 showed the
INVENTORY tab with nothing searching, and DM's queue nudges, coach.dmhint and coach.dmblock, never
run for drill "match", so nothing told him to queue).

While a ▶ match (not an auto one: that one opens on the map) has not seen its map (no
competitive, premier or scrimcomp2v2 GSI mode yet: its "modes"), each tick (coach.practice._tick)
reads CS2's GO button (coach.dmqueue.go_color, read only: no click, no window brought forward,
only while CS2 is the window in front): red (CANCEL SEARCH) is "searching", green (GO) "idle",
anything else (another tab, CS2 not in front) leaves the last state as it was.

  NUDGE_S (45 s, 3 min)   not searching: a desktop notification, "Queue now: PLAY > Premier", and
                          the lock's strip says it (hint(), through coach.dmhint.hint)
  NO_QUEUE_S (6 min)      no search seen yet: the session ends as "no_queue"
  LONG_QUEUE_S (15 min)   a search seen keeps it to here (the guard's MATCH_LAUNCH_GRACE_S): still
                          searching, it ends as "long_queue", a slow queue, not a no-show; the
                          search cancelled since: "no_queue"

Not while he is out of CS2 (coach.matchfocus's "away_t"): that one ends as "left_cs2" in its time.

Its state lives in the session (coach.history keeps "queue_state"): "queue_state" (the last state
read: "searching" or "idle"), "searching_t" (the first search seen), "queue_told" (the nudges
sent).
"""
from __future__ import annotations

import logging
import time
from collections.abc import Callable

from coach import cs2ctl, dmblock, dmqueue, matchfocus

log = logging.getLogger(__name__)

NUDGE_S = (45, 180)       # s after ▶, not searching: "Queue now"
NO_QUEUE_S = 6 * 60       # s after ▶, not searching: it ends as no_queue
LONG_QUEUE_S = 15 * 60    # s after ▶, still searching: it ends as long_queue
QUEUE = "Queue now: PLAY > Premier"
SEARCHING = "Searching for a match: stay in CS2"
STATES = {"red": "searching", "green": "idle"}  # the GO button's color (coach.dmqueue.go_color)

Geo = tuple[int, int, int, int]
See = Callable[[Geo, dmqueue.Grab], str | None]


def hint(a: dict, ev: dict, now: float | None = None) -> str | None:
    """The lock's strip, before the map: queue (from NUDGE_S[0]), or the search going on."""
    if not matchfocus.applies(a, ev):
        return None
    waited = (now or time.time()) - a["started"]
    if a.get("queue_state") == "searching":
        return SEARCHING
    if waited < NUDGE_S[0]:
        return None
    return QUEUE + (f" · no search: it ends at {NO_QUEUE_S // 60} min" if waited >= NUDGE_S[1] else "")


def close(a: dict, ev: dict, now: float | None = None) -> bool:
    """Each tick: read the queue, nudge, end it off its time. True: the session ended."""
    if not matchfocus.applies(a, ev):
        return False
    now = now or time.time()
    waited = now - a["started"]
    was = (a.get("queue_state"), a.get("searching_t"), a.get("queue_told"))
    if st := read():
        a["queue_state"] = st
    if st == "searching" and not a.get("searching_t"):
        a["searching_t"] = round(now, 1)
    told = a.get("queue_told") or []
    if a.get("queue_state") != "searching" and (due := [n for n in NUDGE_S if waited >= n and n not in told]):
        a["queue_told"] = told + due
        dmblock._send(QUEUE, f"No search yet: the session ends at {NO_QUEUE_S // 60} min")
    why = None if a.get("away_t") or waited < (LONG_QUEUE_S if a.get("searching_t") else NO_QUEUE_S) else \
        "long_queue" if a.get("queue_state") == "searching" else "no_queue"  # a search seen: kept to LONG_QUEUE_S
    from coach import practice as P
    if why or (a.get("queue_state"), a.get("searching_t"), a.get("queue_told")) != was:
        P._save_active(a)  # what the history line keeps
    if why:
        log.info("match session: %.0f s before the map, queue %s, ends as %s", waited, a.get("queue_state"), why)
        P._save_active(None, why)
    return bool(why)


def read() -> str | None:
    """CS2's queue as its GO button shows it: 'searching', 'idle', None (not seen)."""
    try:
        return _look(_see)
    except Exception:  # noqa: BLE001 - no X, no CS2 window: not seen
        return None


def _see(geo: Geo, grab: dmqueue.Grab) -> str | None:
    if abs(geo[2] / geo[3] - 16 / 9) > 0.02:  # the points are for 16:9 (coach.dmqueue)
        return None
    return STATES.get(dmqueue.go_color(geo, grab))


def _look(see: See) -> str | None:  # pragma: no cover - his X desktop
    """see(CS2's window geometry, a pixel grab) while CS2 is the window in front, else None."""
    from Xlib import X, display
    if (w := cs2ctl.cs2_window()) is None:
        return None
    d = display.Display()
    try:
        root = d.screen().root
        prop = root.get_full_property(d.intern_atom("_NET_ACTIVE_WINDOW"), X.AnyPropertyType)
        if not prop or prop.value[0] != int(w):
            return None
        win = d.create_resource_object("window", int(w))
        g, pos = win.get_geometry(), win.translate_coords(root, 0, 0)

        def grab(x: int, y: int) -> tuple[int, int, int]:
            b = root.get_image(x, y, 1, 1, X.ZPixmap, 0xFFFFFFFF).data  # BGRA
            return b[2], b[1], b[0]
        return see((-pos.x, -pos.y, g.width, g.height), grab)
    finally:
        d.close()
