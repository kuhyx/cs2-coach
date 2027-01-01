"""How long a session's video must be to get its review frames (coach.sessionreview.video_problem).

A session whose drill logged its "complete" row (every rep done) may be short: review 1797861550's
flow warm-up took 54 s on the map for 40 stops, and its 45 s video (83 %) was rejected by the fixed
60 s floor, so the review got no frames. For such a session the floor is
max(20, min(60, 0.75 x on-map seconds), 0.5 x on-map seconds): that video passes, and a few-second
video of CS2's menu (pick 1797509079-6, 4.6 s) is still rejected.

A session with at least 3 scored reps needs only max(20, 0.5 x on-map seconds), complete or not: the
lock cuts a session before any "complete" line, and review 1798832736's 53 s video of a 72 s trade
session with 5 reps (74 %) was rejected, so it had no stills. Any other session keeps
max(60, 0.5 x on-map seconds)."""
from __future__ import annotations

FLOOR_S = 60     # the floor for a session with no "complete" line and few reps (sessionreview.MIN_S)
SHORT_S = 20     # a lowered floor is never under this
REPS = 3         # scored reps that lower the floor without a "complete" line
SHARE = 0.75     # of his on-map seconds, for a complete session, up to FLOOR_S


def complete(rec: dict) -> bool:
    """The session's rows hold its drill's "complete" line."""
    return any(isinstance(x, dict) and x.get("event") == "complete" for x in rec.get("rows") or [])


def scored(rec: dict) -> int:
    """The session's rep rows with a result, leaving out void and afk ones ("afk", "timeout_afk")."""
    results = (str(x.get("result") or "") for x in rec.get("rows") or [] if isinstance(x, dict))
    return sum(r not in ("", "void") and not r.endswith("afk") for r in results)


def floor(rec: dict) -> float:
    """The shortest video, in seconds, that can show this session."""
    on_map = ((rec.get("evidence") or {}).get("on_map_min") or 0) * 60
    if scored(rec) >= REPS:
        return max(SHORT_S, on_map / 2)
    if complete(rec):
        return max(SHORT_S, min(FLOOR_S, SHARE * on_map), on_map / 2)
    return max(FLOOR_S, on_map / 2)
