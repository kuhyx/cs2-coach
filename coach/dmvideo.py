"""Rule deathmatch, live: the session's video checked at its start, not at its end (review
1797520982: the video was found wanting only by the review, with nothing left to fix).

Once he is on the map, every CHECK_S the newest "<time>_dm.mkv" of the session (scripts/
record_match.sh, coach.video) must have grown since the last look. If it did not, or there is no
such file, the lock's strip says "Video not recording" (coach.dmhint) and the recorder's unit is
restarted (at most RESTARTS times a session), which starts a new file. The warning holds until
the next look and clears once the video grows again. As coach.dmwarn, the lock asks
`coach.practice --live` every 5 s, each a process of its own, so the last look lives in
data/dmvideo.json, keyed by the session's start.
"""
from __future__ import annotations

import json
import time

from coach import video
from coach.paths import ROOT, videos_dir

CHECK_S = 60.0                # on the map this long, then again as often: the video must have grown
RESTARTS = 2                  # restarts of the recorder a session, then only the warning
LEAD_S = 120.0                # a video stamped this long before the start is still the session's
STATE = ROOT / "data" / "dmvideo.json"
VIDEOS = videos_dir()
OFF = "Video not recording"


def _load() -> dict:
    try:
        s = json.loads(STATE.read_text())
    except (OSError, json.JSONDecodeError):
        return {}
    return s if isinstance(s, dict) else {}


def newest(started: float) -> list | None:
    """[name, bytes] of the session's newest DM video (stamped from LEAD_S before its start), or None."""
    hits = []
    for f in VIDEOS.glob("*_dm.mkv"):
        try:
            t = time.mktime(time.strptime(f.name[:17], "%Y-%m-%d_%H%M%S"))
        except ValueError:
            continue
        if t >= started - LEAD_S:
            hits.append(f)
    if not hits:
        return None
    f = max(hits)
    try:
        return [f.name, f.stat().st_size]
    except OSError:
        return None


def look(started: float, now: float) -> str | None:
    """The strip's video warning now, None while the video grows. The first call on the map only
    notes the file; a look every CHECK_S after it; a restart with each look that finds it stuck."""
    s = _load()
    if s.get("started") != started:
        s = {"started": started, "t": now, "file": newest(started), "on": None, "restarts": 0}
    elif now - float(s.get("t") or 0) < CHECK_S:
        return s.get("on")
    else:
        cur = newest(started)
        grew = cur is not None and cur[1] > 0 and cur != s.get("file")
        s |= {"t": now, "file": cur, "on": None if grew else OFF}
        if not grew and s.get("restarts", 0) < RESTARTS:
            video.restart()
            s["restarts"] = s.get("restarts", 0) + 1
            s["on"] = f"{OFF}: restarted it"
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(s))
    return s["on"]
