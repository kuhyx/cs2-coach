"""One launch of the clip CS2 and the keys that drive it (coach.roundclips.run_batch runs it; see there for
how and why). Split from roundclips for size: each step tells the pass's clipstatus.Tracker what it does."""
from __future__ import annotations

import os
import re
import signal
import subprocess
from collections.abc import Callable
from pathlib import Path

from coach import clipcut, cs2procs
from coach.clipcfg import write_cfgs
from coach.clipio import Gone, Io, Yield
from coach.clipwait import refuse

PAD = -0.05  # session seconds from the resume key to the clip's start, see the death times in the commit
TAIL = 0.15  # session seconds recorded past the last clip of a match
KEY_NAP = 0.1  # after a key
RENICE = ["renice", "-n", "19", "-p"]


class Job:
    """One launch of the clip CS2, playing the matches' demos one after the other."""

    def __init__(self, io: Io, cs2: Path, speed: int = clipcut.SPEED):
        self.io, self.cs2, self.speed = io, cs2, speed
        self.game = cs2 / "game"
        self.cfg = self.game / "csgo" / "cfg"
        self.con = self.game / "csgo" / "console.log"
        from coach import roundclips  # noqa: PLC0415 - roundclips imports this module
        work = roundclips.WORK  # read now: tests and the coach move it
        self.log, self.sess = work / "gamescope.log", work / "session.mkv"
        self.gs = self.gst = self.ff = None
        self.stage = ""
        self.display, self.mark, self.t0 = "", 0, 0.0
        self.prog, self.where = None, ""  # the pass's clipstatus.Tracker; "Match 2 of 3: " when there are several

    def say(self, label: str, step: bool = False) -> None:
        """Tell the app what happens now (`step`: the one before it is done), and keep it for a wait's counter."""
        self.stage = f"{self.where}{label}"
        if self.prog:
            self.prog.say(self.stage, step)

    def check(self) -> None:
        if why := refuse():
            raise Yield(why)
        if self.gs.poll() is not None:
            raise Gone("gamescope exited")

    def nap(self, s: float, step: float = 1.0) -> None:
        """Sleep s seconds in steps, giving up the moment the instance is gone or he plays."""
        end = self.io.now() + s
        while True:
            self.check()
            left = end - self.io.now()
            if left <= 0:
                return
            self.io.sleep(min(step, left))

    def wait(self, fn: Callable, timeout: float, what: str, step: float = 1.0):
        start = self.io.now()
        end = start + timeout
        while self.io.now() < end:
            if v := fn():
                return v
            if self.prog:  # the stage with its seconds, so a long wait still moves
                self.prog.beat(f"{self.stage}, {self.io.now() - start:.0f} s of at most {timeout:.0f}")
            self.nap(step, step)
        raise Gone(f"no {what} in {timeout:.0f} s")

    def key(self, k: str, nap: float = KEY_NAP) -> None:
        if not self.display or self.display == ":0":  # never his desktop
            raise Gone("no nested display")
        self.mark = self.con.stat().st_size if self.con.exists() else 0
        self.io.run(["xdotool", "key", k], env={**os.environ, "DISPLAY": self.display}, check=False,
                    capture_output=True, timeout=10)
        self.nap(nap, nap)

    def launch(self) -> None:
        self.sess.parent.mkdir(parents=True, exist_ok=True)
        self.mark = self.con.stat().st_size if self.con.exists() else 0
        entry = self.cs2.parent / "SteamLinuxRuntime_sniper" / "_v2-entry-point"
        cmd = ["nice", "-n", "19", "gamescope", "--backend", "headless", "-W", "1280", "-H", "720", "-w", "1280",
               "-h", "720", "-r", "480", "-f", "--", str(entry), "--verb=waitforexitandrun", "--",
               str(self.game / "cs2.sh"), "-steam", "-novid", "-nosound", "-insecure", "-console", "-condebug",
               "+fps_max", "0", "+exec", "cs2coachclip"]
        with self.log.open("wb") as lf:
            self.gs = self.io.popen(cmd, cwd=self.game, stdout=lf, stderr=subprocess.STDOUT, start_new_session=True,
                                    env={**os.environ, "SteamAppId": "730", "SteamGameId": "730"})

    def _display(self) -> str:
        for pid in cs2procs.clip():
            try:
                env = (self.io.proc / pid / "environ").read_bytes().split(b"\0")
            except OSError:
                continue
            for e in env:
                if e.startswith(b"DISPLAY=") and e[8:] not in (b"", b":0"):
                    return e[8:].decode()
        return ""

    def _node(self) -> str:
        m = re.search(r"stream available on node ID: (\d+)", self.log.read_text(errors="replace"))
        return m.group(1) if m else ""

    def _skipped(self, tick: int | None = None) -> bool:
        """The demo reached `tick` (a loaded one starts anywhere) since the mark: "Demo Skipping finished at tick"."""
        try:
            with self.con.open("rb") as f:
                size = f.seek(0, os.SEEK_END)
                f.seek(self.mark if size >= self.mark else 0)
                b = f.read()
        except OSError:
            return False
        return re.search(rb"Demo Skipping finished at tick %d\b" % tick if tick is not None else
                         rb"Demo Skipping finished at tick \d", b) is not None

    def up(self) -> str:
        """Wait for the instance, the demo and the PipeWire node; renice it; returns the node id."""
        self.say("Starting the hidden CS2, waiting for its window")
        self.display = self.wait(self._display, 150, "nested display")
        self.io.run(RENICE + cs2procs.clip(), check=False, capture_output=True)  # until the shield skips it
        self.say("CS2 is up, loading the demo")
        self.wait(self._skipped, 90, "demo", 0.2)
        self.say("Demo loaded, connecting the video capture")
        return self.wait(self._node, 30, "pipewire node")

    def start_rec(self, node: str) -> None:
        gst = clipcut.NICE + ["gst-launch-1.0", "-q", "pipewiresrc", f"path={node}", "do-timestamp=true", "!",
                              "videorate", "!", f"video/x-raw,framerate={clipcut.rate(self.speed)}/1", "!", "videoconvert", "!",
                              "video/x-raw,format=I420", "!", "fdsink", "fd=1"]
        ff = clipcut.NICE + ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s",
                             "1280x720", "-r", str(clipcut.rate(self.speed)), "-i", "-", "-c:v", "libx264", "-preset",
                             "ultrafast", "-crf", "18", str(self.sess)]
        self.gst = self.io.popen(gst, stdout=subprocess.PIPE)
        self.ff = self.io.popen(ff, stdin=self.gst.stdout)
        self.gst.stdout.close()
        self.t0 = self.io.now()

    def switch(self, m: dict) -> None:
        """Play the next match's demo on the same launch (F6)."""
        self.say("Loading its demo")
        write_cfgs(self.cfg, m)
        (self.cfg / "cs2coachplay.cfg").write_text(f"playdemo {m['dem']}\n")
        self.key("F6", 0)
        self.wait(self._skipped, 90, "demo", 0.2)
        if self.prog:
            self.prog.say(self.stage, True)

    def record(self, m: dict, marks: list[tuple[int, float]]) -> None:
        """Play each clip's window once at SPEED x; marks gets (flag tick, seconds into the session it starts)."""
        for i, (tick, start) in enumerate(m["clips"]):
            self.say(f"Recording clip {i + 1} of {len(m['clips'])}, jumping to it")
            (self.cfg / "cs2coachgo.cfg").write_text(
                f"demo_pause\ndemo_timescale {self.speed}\ndemo_gototick {start}\n")
            self.key("F9", 0)
            self.wait(lambda: self._skipped(start), 60, "skip", 0.05)
            if i == 0:
                self.key("F11")  # demo bar off, only his HUD
            self.key("F10", 0)  # first person (gototick drops it) and resume
            marks.append((tick, self.io.now() - self.t0 + PAD))
            self.say(f"Recording clip {i + 1} of {len(m['clips'])}, playing it")
            # the next goto must not come before the window's end (PAD + CLIP / SPEED), only the last needs a tail
            self.nap(clipcut.CLIP / self.speed + (TAIL if i == len(m["clips"]) - 1 else 0), 0.1)
            if self.prog:
                self.prog.say(f"{self.where}Recorded clip {i + 1} of {len(m['clips'])}", True)

    def stop_rec(self) -> None:
        self.gst.send_signal(signal.SIGINT)
        self.gst.wait(timeout=10)
        self.ff.wait(timeout=30)

    def close(self) -> None:
        """SIGKILL everything of ours (CS2 must never get to write his settings on exit)."""
        for p in (self.gst, self.ff):
            if p and p.poll() is None:
                p.kill()
        if self.gs:
            try:
                self.io.killpg(self.gs.pid, signal.SIGKILL)
            except OSError:
                pass
        for pid in cs2procs.clip():  # the container may have left our process group
            try:
                self.io.kill(int(pid), signal.SIGKILL)
            except OSError:
                pass
        for _ in range(20):
            if not cs2procs.clip():
                return
            self.io.sleep(0.25)
