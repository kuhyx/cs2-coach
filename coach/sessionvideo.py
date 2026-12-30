"""The session's screen video for its review: which file it is, and why a review has no stills.

Review 1798651269 (spray, 14 min) had no stills and no word why. Its video was there and complete:
the recorder was already running when he started, so 2026-12-30_181718_session.mkv is stamped 231 s
before the session's start, and only files stamped from LEAD_S before it were looked at. The same
hid the video of flow session 1797772732.

  find    a video started from LEAD_S before the session to its end, its drill's first; else the one
          the recorder started last before that, if it was still written to at the session's end.
          Never for a match: its video starts at its map (coach.matchvideo, which may delete it).
  within  no still from such a video's minutes before the session (another drill, his desktop).
  note    the review's "video_note", for Claude and in its json: a rejected or unkept video's own
          reason, else NO_FILE or NO_STILLS; None once it has stills.
"""
from __future__ import annotations

import time
from pathlib import Path

LEAD_S = 120.0        # started this long before the session: still its own
END_SLACK_S = 10.0    # the recorder's last write this close to the session's end: it covers it
NO_FILE = "no video file"
NO_STILLS = "video has no stills"


def stamp(f: Path) -> float | None:
    """The unix time in the video's name ("2026-12-30_181718_session.mkv"), None without one."""
    try:
        return time.mktime(time.strptime(f.name[:17], "%Y-%m-%d_%H%M%S"))
    except ValueError:
        return None


def find(rec: dict, folder: Path) -> Path | None:
    """The session's video in `folder` (see the module). Its drill's first: review 1797520982 took
    the next drill's video, started 0.2 s after its end, for its own 540 s one."""
    lo, hi = rec["started"] - LEAD_S, rec["ended"] - 1
    all_ = [(t, f) for f in sorted(folder.glob("*.mkv")) if (t := stamp(f)) is not None]
    hits = [f for t, f in all_ if lo <= t <= hi]
    if hits := [f for f in hits if f.stem.endswith(f"_{rec.get('drill')}")] or hits:
        return hits[-1]
    early = [f for t, f in all_ if t < lo]
    if rec.get("drill") == "match" or not early or early[-1].stat().st_mtime < rec["ended"] - END_SLACK_S:
        return None
    return early[-1]


def within(rec: dict, mkv: Path, plan: dict) -> dict:
    """coach.drillframes' `plan` with the video's time before the session cut out ("away")."""
    t = stamp(mkv)
    if t is None or t >= rec["started"]:
        return plan
    return plan | {"away": [*(plan.get("away") or []), (t, rec["started"])]}


def note(bad: str | None, mkv: Path | None, frames: list) -> str | None:
    """Why the review has no stills (`bad`: a rejected video's reason, its `mkv` is None then)."""
    return bad or (NO_FILE if mkv is None else None if frames else NO_STILLS)
