"""The cut of the POV clips (coach.roundclips): each 8 s clip was played at SPEED x, so it is 8/SPEED s of the
session recording (captured at RATE fps); the cut slows it back to real time and drops it to 30 fps.
All cuts of a launch run at once, niced to 19 (24 cores, each one a second or two of CPU)."""
from __future__ import annotations

import os
import subprocess
from collections.abc import Callable
from pathlib import Path

SPEED = 8  # demo_timescale while recording; 10 gave only 188 unique frames of 240, 8 gives 232-239
RATE = 240  # session capture fps: SPEED x 30
CLIP = 8  # seconds of a clip, at real time
NICE = ["nice", "-n", "19"]


def cut_cmd(sess: Path, off: float, dst: Path) -> list[str]:
    return NICE + ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{off:.3f}", "-t", f"{CLIP / SPEED:.3f}", "-i",
                   str(sess), "-vf", f"setpts={SPEED}*PTS", "-r", "30", "-c:v", "libx264", "-preset", "veryfast",
                   "-crf", "23", "-an", "-f", "matroska", str(dst)]


def cut_all(popen: Callable, sess: Path, jobs: list[tuple[float, Path]]) -> list[Path]:
    """Cut each (offset into the session, clip file); the clips that came out, in order."""
    done, width = [], os.cpu_count() or 4
    for i in range(0, len(jobs), width):
        batch = []
        for off, dst in jobs[i:i + width]:
            dst.parent.mkdir(parents=True, exist_ok=True)
            tmp = dst.with_name(dst.name + ".part")
            p = popen(cut_cmd(sess, off, tmp), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            batch.append((p, tmp, dst))
        for p, tmp, dst in batch:
            if p.wait() == 0 and tmp.is_file() and tmp.stat().st_size:
                tmp.replace(dst)
                done.append(dst)
            else:
                tmp.unlink(missing_ok=True)
    return done
