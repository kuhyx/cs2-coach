"""▶ match no-shows: a match session that never reached its map, tagged and counted per day (review
1797685834: a 30-minute ▶ match ran 1832 s with seen_map false and was only recorded "dropped";
the no-show streak of idea 1797510961-2, coach.review.no_shows, only told DM's plan).

kind(): a match history row that never saw its map is one of
  "no_queue"   never queued (coach.matchqueue's end, or a "dropped" one with nothing else known)
  "long_queue" queued, but no match came (the end, or a "dropped" one whose queue was searching)
  "left_cs2"   CS2 not in front (coach.matchfocus's end, or a "dropped" one off focus most of it)
Its own why when it is one of them, else from what the row has (coach.history.record tags a
"dropped" match by it). streak(): those in a row that day, the latest first, up to a match that
reached its map (an auto match he queued himself too).

After one or more, the next ▶ match opens with FLOW_MIN of the counter-strafe flow, which loads
straight onto a map (coach.leadin), and the coach then starts the match session itself (its
"then"), telling him at once to queue (nudge): no bare ▶ match again. The Premier queue is not
clicked for him: coach.dmqueue knows Deathmatch's menu points only, Premier's were never measured.
"""
from __future__ import annotations

MATCH = "match"
WHYS = ("no_queue", "long_queue", "left_cs2")
SEARCHING = ("searching", "queued")  # a match queue state that was searching (coach.dmqueue: "queued")
FLOW = "flow"
FLOW_MIN = 3  # minutes of flow before the match (coach.dmwarmup.AGAIN_MIN's length)
HEAD, BODY = "Match: queue now", "PLAY > Premier, then GO ({n} start(s) today never reached a map)"


def kind(r: dict) -> str | None:
    """A match row's no-show kind (None: not a match, or it reached the map)."""
    if r.get("drill") != MATCH:
        return None
    if r.get("why") in WHYS:
        return str(r["why"])
    ev = r.get("evidence") or {}
    if ev.get("seen_map") is not False:
        return None
    if 2 * (r.get("off_focus_s") or 0) >= (ev.get("elapsed_s") or 0) > 0:
        return "left_cs2"
    return "long_queue" if r.get("queue_state") in SEARCHING else "no_queue"


def streak(h: list[dict], day: str) -> int:
    """Match no-shows in a row on `day` (`h`: coach.history.load()), the latest one first."""
    n = 0
    for r in reversed(h):
        if r.get("drill") != MATCH or r.get("date") != day:
            continue
        if kind(r) is None:
            break
        n += 1
    return n


def nudge(n: int) -> None:
    """The match after the flow: queue it now (he is back in the menu as the flow's server stops)."""
    from coach import dmblock  # late: dmblock -> dmmaps -> history -> here is a cycle (coach.ingest died on it)
    dmblock._send(HEAD, BODY.format(n=n))
