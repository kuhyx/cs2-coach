"""The cut of the POV clips (coach.roundclips): each 8 s clip was played at `speed` x, so it is 8/speed s of the
session recording (captured at speed x 30 fps); the cut slows it back to real time and drops it to 30 fps.
All cuts of a launch run at once, niced to 19 (24 cores, each one a second or two of CPU).

Then every clip is counted for distinct frames (ffmpeg mpdecimate): the headless CS2 cannot render the
speed x 30 fps a fast timescale needs, the recorder repeats frames and the clip jumps (kuhy, 2026-12-19: "the
videso are now unwatchable, they hjump around"). A clip under MIN_DISTINCT is cut again at a slower pass."""
from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Callable
from pathlib import Path

# demo_timescale of the passes: a clip too jumpy at one is recorded again at the next. Measured on 21 clips (3 matches),
# fewest distinct frames of 240: 8x 36, 4x 202-227 (5 of 21 under 95 %), 3x 213 (1 of 21), 2x 232 (none). CS2's main
# thread is the limit (about 4 cores busy, 100+ fps on the heaviest scenes), not the niced recorder (un-niced was no better).
LADDER = (2, 1)
SPEED = LADDER[0]
CLIP = 8  # seconds of a clip, at real time
FPS = 30
MIN_DISTINCT = 228  # of CLIP * FPS = 240 frames: 95 %
NICE = ["nice", "-n", "19"]


def rate(speed: int) -> int:
    """Session capture fps."""
    return speed * FPS


def cut_cmd(sess: Path, off: float, dst: Path, speed: int = SPEED) -> list[str]:
    return NICE + ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{off:.3f}", "-t", f"{CLIP / speed:.3f}", "-i",
                   str(sess), "-vf", f"setpts={speed}*PTS", "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast",
                   "-crf", "23", "-an", "-f", "matroska", str(dst)]


def cut_all(popen: Callable, sess: Path, jobs: list[tuple[float, Path]], speed: int = SPEED) -> list[Path]:
    """Cut each (offset into the session, clip file); the clips that came out, in order."""
    done, width = [], os.cpu_count() or 4
    for i in range(0, len(jobs), width):
        batch = []
        for off, dst in jobs[i:i + width]:
            dst.parent.mkdir(parents=True, exist_ok=True)
            tmp = dst.with_name(dst.name + ".part")
            p = popen(cut_cmd(sess, off, tmp, speed), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            batch.append((p, tmp, dst))
        for p, tmp, dst in batch:
            if p.wait() == 0 and tmp.is_file() and tmp.stat().st_size:
                tmp.replace(dst)
                done.append(dst)
            else:
                tmp.unlink(missing_ok=True)
    return done


def distinct_cmd(clip: Path) -> list[str]:
    return NICE + ["ffmpeg", "-hide_banner", "-i", str(clip), "-vf", "mpdecimate=hi=200:lo=100:frac=0.1", "-f", "null", "-"]


def distinct_all(popen: Callable, clips: list[Path]) -> dict[Path, int]:
    """Distinct frames of each clip (mpdecimate's output count; 0 when ffmpeg says nothing), a chunk at once."""
    out, width = {}, os.cpu_count() or 4
    for i in range(0, len(clips), width):
        procs = [(c, popen(distinct_cmd(c), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)) for c in clips[i:i + width]]
        for c, p in procs:
            n = re.findall(rb"frame=\s*(\d+)", p.communicate()[1] or b"")
            out[c] = int(n[-1]) if n else 0
    return out


def finish(popen: Callable, sess: Path, jobs: list[tuple[float, Path]], speed: int,
           say: Callable[[str], None] = lambda _: None) -> tuple[list[Path], list[Path]]:
    """Cut the clips out of the session recording (deleted after) and count their distinct frames: (smooth clips,
    rough ones). A smooth take replaces the clip. A rough one is deleted for a slower pass, but at the last speed
    the best rough take stays, marked `<tick>.rough` with its count (main records it again on a later run): he
    never ends up with fewer clips."""
    take = lambda d: d.with_name(d.name + ".take")  # noqa: E731
    say(f"Cutting {len(jobs)} clips out of the recording (encoding)")
    made = cut_all(popen, sess, [(off, take(d)) for off, d in jobs], speed)
    sess.unlink(missing_ok=True)
    say(f"Checking that {len(made)} clips are smooth")
    dst, counts = {take(d): d for _, d in jobs}, distinct_all(popen, made)
    good, rough = [], []
    for t in made:
        d, n = dst[t], counts[t]
        mark = d.with_suffix(".rough")
        held = int(mark.read_text()) if mark.exists() else MIN_DISTINCT if d.exists() else 0
        if n >= MIN_DISTINCT:
            t.replace(d)
            mark.unlink(missing_ok=True)
            good.append(d)
            continue
        if speed <= LADDER[-1] and n > held:
            t.replace(d)
            mark.write_text(str(n))
        t.unlink(missing_ok=True)
        rough.append(d)
    return good, rough
