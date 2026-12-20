"""A review frame the flash whited out, taken again a little later (review 1797758181: the landing
views at t=11.9 and t=96.8 were pure white, a self-flash or the camera on the burst hid where the
flash landed, the 430 u miss too).

A moment with "clear_s" (coach.nadeframes' landing view) has its frame looked at once grabbed:
a mean brightness over WHITE_MEAN is white (review 1797759620: a frame at 0.96 had only 80 % of its
pixels at 235), and it is grabbed again RETAKE_S later, as long as that is at most clear_s after
the first, until one is not white. Its "at" says so: "(retaken 1.5 s later: white)".
Still white at the end (review 1797759620: three landing views stayed white 1.5 to 2 s later): the
frame LATE_S after the burst (his own view again), and if that is white too the one JUST_BEFORE_S
before the burst, the flash in the air over the ring, "just before the pop". When none of them
helps the first frame stays, ", still white".
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Callable

WHITE_MEAN = 0.9      # a mean grey over this share of 255: the frame shows nothing
RETAKE_S = 0.5        # a white frame is taken again this much later
LATE_S = 4.0          # a landing view still white is taken again this long after the burst
JUST_BEFORE_S = 0.2   # and, if that is white too, this long before it
SMALL_W = 96          # the frame is judged at this width


def white(f: Path) -> bool:
    """Whether the frame at f is brighter than WHITE_MEAN; False without it or ffmpeg."""
    if not f.is_file():
        return False
    try:
        px = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(f), "-vf", f"scale={SMALL_W}:-1",
                             "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, timeout=60,
                            check=False).stdout
    except (OSError, subprocess.TimeoutExpired):
        return False
    return bool(px) and sum(px) > WHITE_MEAN * 255 * len(px)


def _other(mkv: Path, m: dict, f: Path, nxt: Path, grab: Callable[[Path, float, Path], bool]) -> dict | None:
    """The moment m with its frame at f replaced by the one LATE_S after its burst, or else JUST_BEFORE_S
    before it (a landing view white to its end; see the module); None when neither could be taken."""
    burst = m["t"] + m["lead"]
    for dt, name in ((LATE_S, f"the view {LATE_S:g} s after the burst"),
                     (-JUST_BEFORE_S, f"just before the pop, {JUST_BEFORE_S:g} s before the burst")):
        if burst + dt >= 0 and grab(mkv, round(burst + dt, 2), nxt):
            if dt < 0 or not white(nxt):
                nxt.replace(f)
                at = re.sub(r"^the landing view [\d.]+ s after the burst", f"{name} (the landing view stayed white)", m["at"])
                return m | {"t": round(burst + dt, 2), "at": at}
    return None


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
    if w and (o := _other(mkv, m, f, nxt, grab)):
        return o
    nxt.unlink(missing_ok=True)
    at = m["at"] + (f" (retaken {t - t0:.1f} s later: white)" if t > t0 else "") + (", still white" if w else "")
    return m | {"t": t, "at": at}
