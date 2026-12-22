"""How long a session's video must be to get its review frames (coach.sessionreview.video_problem).

A session whose drill logged its "complete" row (every rep done) may be short: review 1797861550's
flow warm-up took 54 s on the map for 40 stops, and its 45 s video (83 %) was rejected by the fixed
60 s floor, so the review got no frames. For such a session the floor is
max(20, min(60, 0.75 x on-map seconds), 0.5 x on-map seconds): that video passes, and a few-second
video of CS2's menu (pick 1797509079-6, 4.6 s) is still rejected. Any other session keeps
max(60, 0.5 x on-map seconds)."""
from __future__ import annotations

FLOOR_S = 60     # the floor for a session that never logged "complete" (sessionreview.MIN_S)
SHORT_S = 20     # a complete session's video is never shorter than this
SHARE = 0.75     # of his on-map seconds, for a complete session, up to FLOOR_S


def complete(rec: dict) -> bool:
    """The session's rows hold its drill's "complete" line."""
    return any(isinstance(x, dict) and x.get("event") == "complete" for x in rec.get("rows") or [])


def floor(rec: dict) -> float:
    """The shortest video, in seconds, that can show this session."""
    on_map = ((rec.get("evidence") or {}).get("on_map_min") or 0) * 60
    if complete(rec):
        return max(SHORT_S, min(FLOOR_S, SHARE * on_map), on_map / 2)
    return max(FLOOR_S, on_map / 2)
