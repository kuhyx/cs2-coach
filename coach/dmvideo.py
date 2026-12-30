"""Rule deathmatch, live: the session's video checked at its start, not at its end (review
1797520982: the video was found wanting only by the review, with nothing left to fix).

Once he is on the map, every CHECK_S the newest "<time>_dm.mkv" of the session (scripts/
record_match.sh, coach.video) must have grown since the last look. If it did not, or there is no
such file, the lock's strip says "Video not recording" (coach.dmhint) and the recorder's unit is
restarted (at most RESTARTS times a session), which starts a new file. The warning holds until
the next look and clears once the video grows again. As coach.dmwarn, the lock asks
`coach.practice --live` every 5 s, each a process of its own, so the last look lives in
data/dmvideo.json, keyed by the session's start.

Recoil Master has the same check and restarts, without the words (coach.dmhint: he can do nothing
about them, and the drill has one line). Its video is the newest of any drill's name that was
written to since the session's start: a recorder already running then keeps its file and its older
name (review 1798651269: "_session", stamped 231 s before the start), and is not restarted.
"""
from __future__ import annotations

import json
import time

from coach import sessionvideo, video
from coach.paths import ROOT, videos_dir

CHECK_S = 60.0                # on the map this long, then again as often: the video must have grown
RESTARTS = 2                  # restarts of the recorder a session, then only the warning
LEAD_S = 120.0                # a video stamped this long before the start is still the session's
STATE = ROOT / "data" / "dmvideo.json"
VIDEOS = videos_dir()
OFF = "Video ✗"


def _load() -> dict:
    try:
        s = json.loads(STATE.read_text())
    except (OSError, json.JSONDecodeError):
        return {}
    return s if isinstance(s, dict) else {}


def newest(started: float, drill: str = "dm") -> list | None:
    """[name, bytes] of the session's newest video, or None: a DM's own (stamped from LEAD_S before
    its start), another drill's of any name still written to since the start."""
    dm = drill == "dm"
    hits = [f for f in VIDEOS.glob("*_dm.mkv" if dm else "*.mkv")
            if (t := sessionvideo.stamp(f)) is not None and (not dm or t >= started - LEAD_S)]
    if not hits:
        return None
    f = max(hits)
    try:
        st = f.stat()
    except OSError:
        return None
    return [f.name, st.st_size] if dm or st.st_mtime >= started else None


def look(started: float, now: float, drill: str = "dm") -> str | None:
    """The strip's video warning now, None while the video grows. The first call on the map only
    notes the file; a look every CHECK_S after it; a restart with each look that finds it stuck."""
    s = _load()
    if s.get("started") != started:
        s = {"started": started, "t": now, "file": newest(started, drill), "on": None, "restarts": 0}
    elif now - float(s.get("t") or 0) < CHECK_S:
        return s.get("on")
    else:
        cur = newest(started, drill)
        grew = cur is not None and cur[1] > 0 and cur != s.get("file")
        s |= {"t": now, "file": cur, "on": None if grew else OFF}
        if not grew and s.get("restarts", 0) < RESTARTS:
            video.restart()
            s["restarts"] = s.get("restarts", 0) + 1
            s["on"] = f"{OFF} ⟳"
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(s))
    return s["on"]
