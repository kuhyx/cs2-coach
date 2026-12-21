"""Phone-sized copies of the session videos and the round clips (kuhy, 2026-12-21: "compress them so that no
video is bigger than 10 MB ... they will be visible on the phone screen so their resolution does not have to
be as big as the desktop ones").

The phone keeps every video for the times the PC is out of reach (the app's offline copy), so it gets these
copies, never the 1080p originals (the desktop app and the originals stay as they are). One copy is
data/phone/videos/<review id>.mp4 or data/phone/clips/<match>_<tick>.mp4, H.265 and under LIMIT bytes
always: the picture's size and rate come from the bytes per second the video's length leaves
(`plan`; an 8 s clip keeps 720p at several Mbit/s, the whole 10 MB it can have, an hour of DM 180p at 8 fps), the audio only where that is plenty.
A copy that still comes out over the limit is made again at three quarters of the rate, and a copy that
cannot get under it is not kept.

`python -m coach.phonevideo` makes the missing ones, clips first, then videos newest first, one process at a
time (a flock), niced and ionice idle so his game is untouched. The app's route starts it (`kick`) when it
asks for a copy that is not there yet, and answers "preparing" until it is.
"""
from __future__ import annotations

import fcntl
import json
import os
import subprocess
import sys
from collections.abc import Callable, Iterator
from pathlib import Path

from coach import roundclips, sessionreview
from coach.paths import ROOT

LIMIT = 10_000_000  # no copy is bigger (10 MB, decimal: it holds whichever 10 MB he means)
AIM = 8_800_000  # bytes a copy aims at: the container and the rate control add ~7 %
MAX_BPS = 10_000_000  # a few seconds of video do not need more than this, whatever the budget would allow
AUDIO_BPS = 32_000
AUDIO_FROM = 400_000  # total bits per second from which the sound is kept
# (height, frames per second, least video bits per second): the first rung the budget reaches
LADDER = ((720, 30, 1_800_000), (540, 30, 600_000), (432, 30, 350_000), (360, 24, 200_000), (288, 15, 110_000), (216, 10, 60_000),
          (180, 8, 0))
TRIES = 3
OUT = ROOT / "data" / "phone"
LOCK = OUT / ".lock"
Run = Callable[..., subprocess.CompletedProcess]


class TooBig(Exception):
    """The copy stayed over LIMIT after every try."""


def video_out(review_id: str) -> Path:
    return OUT / "videos" / f"{review_id}.mp4"


def clip_out(mid: str, tick: str) -> Path:
    return OUT / "clips" / f"{mid}_{tick}.mp4"


def ready(src: Path, out: Path) -> bool:
    """Whether [out] is a finished copy of [src] (a re-recorded source makes it stale)."""
    try:
        return out.stat().st_mtime >= src.stat().st_mtime
    except OSError:
        return False


def plan(seconds: float, scale: float = 1.0) -> dict:
    """The picture and rates a video of [seconds] gets; [scale] lowers the rate for a retry."""
    total = min(AIM * 8 / max(seconds, 1.0), MAX_BPS) * scale
    audio = AUDIO_BPS if total >= AUDIO_FROM else 0
    video = int(total - audio)
    height, fps, _ = next(r for r in LADDER if video >= r[2] or r is LADDER[-1])
    return {"height": height, "fps": fps, "video_bps": max(video, 1000), "audio_bps": audio}


def command(src: Path, dst: Path, p: dict) -> list[str]:
    v = p["video_bps"]
    audio = ["-c:a", "aac", "-b:a", str(p["audio_bps"]), "-ac", "1"] if p["audio_bps"] else ["-an"]
    return ["nice", "-n", "19", "ionice", "-c3", "ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(src),
            "-vf", f"fps={p['fps']},scale=-2:'min({p['height']},ih)'", "-pix_fmt", "yuv420p",
            "-c:v", "libx265", "-preset", "medium", "-b:v", str(v), "-maxrate", str(int(v * 1.4)),
            "-bufsize", str(v * 2), "-x265-params", "log-level=error", "-tag:v", "hvc1", *audio,
            "-movflags", "+faststart", "-threads", "4", "-f", "mp4", str(dst)]


def seconds_of(src: Path, run: Run = subprocess.run) -> float:
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(src)],
            capture_output=True, text=True, check=False)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def compress(src: Path, out: Path, run: Run = subprocess.run) -> int:
    """Makes [out] from [src]; its size. Raises TooBig, or CalledProcessError when ffmpeg fails."""
    seconds = seconds_of(src, run)
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_name(out.name + ".part")
    scale = 1.0
    for _ in range(TRIES):
        run(command(src, part, plan(seconds, scale)), check=True, capture_output=True)
        size = part.stat().st_size
        if size <= LIMIT:
            os.replace(part, out)
            return size
        scale *= 0.75
    part.unlink(missing_ok=True)
    raise TooBig(f"{src.name}: {size} bytes")


def jobs() -> Iterator[tuple[str, Path, Path]]:
    """(name, source, copy) of every video worth a copy: the round clips, then the session videos, newest first."""
    for f in sorted(roundclips.CLIPS.glob("*/*.mkv"), key=lambda f: f.stat().st_mtime, reverse=True):
        yield f"clip {f.parent.name}/{f.stem}", f, clip_out(f.parent.name, f.stem)
    for f in sorted(sessionreview.REVIEWS.glob("*.json"), reverse=True):
        try:
            src = Path(str(json.loads(f.read_text()).get("video") or ""))
        except (OSError, ValueError):
            continue
        if src.suffix and src.is_file():
            yield f"video {f.stem}", src, video_out(f.stem)


def failed(src: Path, out: Path) -> bool:
    """Whether a try at this very source already failed (a marker newer than it)."""
    mark = out.with_name(out.name + ".fail")
    try:
        return mark.stat().st_mtime >= src.stat().st_mtime
    except OSError:
        return False


def make_missing(run: Run = subprocess.run) -> dict:
    """Makes every copy that is missing; {name: error} of the ones that failed."""
    errors: dict[str, str] = {}
    for name, src, out in jobs():
        if ready(src, out) or failed(src, out):
            continue
        try:
            compress(src, out, run)
        except (TooBig, subprocess.CalledProcessError, OSError) as e:
            errors[name] = str(e)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.with_name(out.name + ".fail").write_text(str(e))
    return errors


def _lock() -> int | None:
    """The worker lock's descriptor, or None while another worker holds it."""
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(LOCK, os.O_WRONLY | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return None
    return fd


def kick() -> bool:
    """Starts the worker in the background unless one runs; whether it was started."""
    fd = _lock()
    if fd is None:
        return False
    os.close(fd)  # the worker takes it again at once
    subprocess.Popen([sys.executable, "-m", "coach.phonevideo"], cwd=ROOT, start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True


def serve(src: Path, out: Path) -> Path | tuple[int, bytes, str, dict]:
    """The copy to stream, or the answer "preparing" (409) while the worker makes it."""
    if ready(src, out):
        return out
    if failed(src, out):
        return 404, b'{"error":"phone copy"}', "application/json", {}
    kick()
    return 409, b'{"error":"preparing"}', "application/json", {}


def main() -> int:
    fd = _lock()
    if fd is None:
        return 0
    errors = make_missing()
    for name, e in errors.items():
        print(f"{name}: {e}", file=sys.stderr)
    os.close(fd)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
