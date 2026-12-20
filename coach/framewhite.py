"""A review frame the flash whited out, taken again a little later (review 1797758181: the landing
views at t=11.9 and t=96.8 were pure white, a self-flash or the camera on the burst hid where the
flash landed, the 430 u miss too).

A moment with "clear_s" (coach.nadeframes' landing view) has its frame looked at once grabbed:
over WHITE_SHARE of its pixels at WHITE_LEVEL or brighter is white, and it is grabbed again
RETAKE_S later, as long as that is at most clear_s after the first, until one is not white.
Its "at" says so: "(retaken 1.5 s later: white)", and ", still white" when the last one was too.
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Callable

WHITE_LEVEL = 235     # a grey this bright counts as white (0..255)
WHITE_SHARE = 0.95    # over this share of white pixels: the frame shows nothing
RETAKE_S = 0.5        # a white frame is taken again this much later
SMALL_W = 96          # the frame is judged at this width


def white(f: Path) -> bool:
    """Whether the frame at f is over WHITE_SHARE white; False without it or ffmpeg."""
    if not f.is_file():
        return False
    try:
        px = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(f), "-vf", f"scale={SMALL_W}:-1",
                             "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, timeout=60,
                            check=False).stdout
    except (OSError, subprocess.TimeoutExpired):
        return False
    return bool(px) and sum(b >= WHITE_LEVEL for b in px) > WHITE_SHARE * len(px)


def clear(mkv: Path, m: dict, f: Path, grab: Callable[[Path, float, Path], bool]) -> dict:
    """The picked moment m, whose frame is at f, with its "t" and "at" after the retakes (see the module)."""
    if "clear_s" not in m:
        return m
    t0 = t = m["t"]
    nxt = f.with_name(f"{f.stem}_next{f.suffix}")
    while (w := white(f)) and t + RETAKE_S <= t0 + m["clear_s"] + 1e-6:
        if not grab(mkv, round(t + RETAKE_S, 2), nxt):
            break
        nxt.replace(f)
        t = round(t + RETAKE_S, 2)
    at = m["at"] + (f" (retaken {t - t0:.1f} s later: white)" if t > t0 else "") + (", still white" if w else "")
    return m | {"t": t, "at": at}
