"""A ▶ match's screen video starts at its map, not at ▶ (review 1797685834: a Premier match
session ran 30.5 min with seen_map false, and its 1831 s video held about 25 min of his other
apps, a study app and a web form: nothing for the review, and a privacy cost).

  start     practice._start leaves a ▶ match's video off (recording.start: waits()).
  follow    each tick (practice._tick through recording.follow): the first one whose evidence has
            seen_map true starts it and sets a["video"], as a server drill's first rep does.
  pauses    on the map, scripts/record_match.sh pauses the recorder while CS2 is not the window in
            front for 10 s, and resumes it when CS2 is back (coach.videogaps maps the frames).
  unkept    the review (coach.sessionreview) of a match that never saw its map deletes a video of
            it (one left from before this change) and tells Claude NOTE instead of showing frames.

An auto match (coach.automatch) opens on the map and is never recorded, as before.
"""
from __future__ import annotations

import time
from pathlib import Path

from coach import video, videogaps

NOTE = "no match: video not kept"


def waits(a: dict) -> bool:
    """A ▶ match session: its video waits for its map."""
    return a.get("drill") == "match" and not a.get("auto") and not a.get("server")


def follow(a: dict, ev: dict) -> bool:
    """Start the video on the first tick that saw the map; sets a["video"]. True when it started now."""
    if a.get("video") or not ev.get("seen_map"):
        return False
    video.start()
    a["video"] = time.time()
    return True


def unkept(rec: dict, mkv: Path | None) -> tuple[Path | None, str | None]:
    """(the video the review may use, its note). A match session that never saw its map: no video,
    NOTE; one named for a match is deleted (with its pauses file), another drill's is left alone."""
    if rec.get("drill") != "match" or (rec.get("evidence") or {}).get("seen_map") is not False:
        return mkv, None
    if mkv and mkv.stem.endswith("_match"):
        mkv.unlink(missing_ok=True)
        videogaps.sidecar(mkv).unlink(missing_ok=True)
    return None, NOTE
