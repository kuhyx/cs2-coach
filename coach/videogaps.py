"""The stretches a session's video was paused (coach.matchvideo: a ▶ match's recorder pauses while
CS2 is not in front), so the review's frames land on the second of the video that shows a moment.

scripts/record_match.sh writes them next to the video, <stem>.pauses, one line per change:
"<unix time> pause" or "<unix time> resume". A pause never resumed lasts to the file's last
write (the recorder was stopped while paused). No file: the video ran without a break.
"""
from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

Gaps = Sequence[tuple[float, float]]


def sidecar(mkv: Path) -> Path:
    return mkv.with_suffix(".pauses")


def read(mkv: Path) -> list[tuple[float, float]]:
    """The video's pauses as (paused at, resumed at) unix times, oldest first; [] without any."""
    try:
        lines = sidecar(mkv).read_text().split("\n")
    except OSError:
        return []
    out: list[tuple[float, float]] = []
    at = None
    for line in lines:
        try:
            t, what = line.split()
            u = float(t)
        except ValueError:
            continue  # a blank or half-written line
        if what == "pause" and at is None:
            at = u
        elif what == "resume" and at is not None:
            out.append((at, u))
            at = None
    if at is not None:
        try:
            out.append((at, max(at, mkv.stat().st_mtime)))
        except OSError:
            pass  # the video is gone: no end to take
    return out


def total(gaps: Gaps) -> float:
    """Seconds paused in all."""
    return sum(b - a for a, b in gaps)


def video_t(u: float, start: float, gaps: Gaps = ()) -> float:
    """The second of the video at unix time u: its time since the start less the pauses before
    it (inside a pause: the second the pause began)."""
    return u - start - sum(min(b, max(u, a)) - a for a, b in gaps)


def paused(u: float, gaps: Gaps = ()) -> bool:
    """u falls inside a pause: the video has no frame of it."""
    return any(a < u < b for a, b in gaps)


def unix(t: float, start: float, gaps: Gaps = ()) -> float:
    """The unix time of second t of the video (the inverse of video_t)."""
    u = start + t
    for a, b in gaps:
        if a < u:
            u += b - a
    return u
