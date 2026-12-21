"""POV clips of his flagged rounds, recorded from the demo by a hidden headless CS2 (kuhy, 2026-12-19:
"make it so it can do it even when I am at pc without intervening with my work and not waiting me").

The clip CS2 runs inside `gamescope --backend headless` (its own Xwayland and PipeWire node, nothing
on :0), niced to 19, started as `+exec cs2coachclip` so coach.cs2procs / the shield tell it from his.
Keys go by xdotool to that nested DISPLAY only (read from the CS2 process, never empty, never :0):
the launch cfg plays the demo and binds F7 resume, F8 pause, F9 goto, F10 first person, F11 demo bar.
One gst -> ffmpeg consumer records the whole launch (a second PipeWire consumer crashed gamescope), all the
matches on that one launch (F6 plays the next demo), each clip at demo_timescale `speed` (coach.clipcut slows
it back to real time, drops the clips with too few distinct frames, and main records those again at the next
slower speed of clipcut.LADDER): 6 s before his death to 2 s after, into reports/clips/<id>/<tick>.mkv.

It never runs while his CS2 or a drill session is up and stops at once, leaving nothing, when he
starts CS2 meanwhile. data/clips.lock (coach.cliplock) makes the GSI receiver ignore the instance's
posts. The instance is SIGKILLed so CS2 never rewrites his userdata, whose files are restored anyway."""
from __future__ import annotations

import json
import os
import re
import signal
import subprocess
from collections.abc import Callable
from pathlib import Path

from coach import cliplock, clipcut, clipstatus, clipwait, cs2procs
from coach.clipcfg import CFGS, write_cfgs
from coach.clipio import Gone, Io, Yield
from coach.clipwait import refuse
from coach.clipuser import restore, snapshot
from coach.paths import DEMOS, MATCHES, REPORTS, cs2_dir, main_root

ID = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")
CLIPS = REPORTS / "clips"
WORK = main_root() / "data" / "clips"  # session.mkv, gamescope.log, fails.json
TPS, BEFORE, AFTER, DEATH_LAG = 64, 6, 2, 320  # the flag is 5 s (320 ticks) before the death
PAD = -0.05  # session seconds from the resume key to the clip's start, see the death times in the commit
TAIL = 0.15  # session seconds recorded past the last clip of a match
KEY_NAP = 0.1  # after a key
MAX_TRIES = 3  # failed launches per match before it is left alone
RENICE = ["renice", "-n", "19", "-p"]


def clip_file(mid: str, tick) -> Path | None:
    if not ID.match(mid) or mid.startswith(".") or not str(tick).isdigit():
        return None
    f = CLIPS / mid / f"{tick}.mkv"
    return f if f.is_file() else None


def clip_url(mid: str, flag: dict) -> str | None:
    """The "clip" field of a flagged round: its mkv's URL, or None while it is not recorded."""
    return f"/api/clip/{mid}/{flag['tick']}" if clip_file(mid, flag["tick"]) else None


def start_tick(flag: dict) -> int:
    return max((flag.get("death_tick") or flag["tick"] + DEATH_LAG) - BEFORE * TPS, 0)


def _fails() -> dict:
    try:
        return json.loads((WORK / "fails.json").read_text())
    except (OSError, ValueError):
        return {}


def _bump(mid: str, n: int | None = None) -> None:
    f = _fails()
    f[mid] = f.get(mid, 0) + 1 if n is None else n
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "fails.json").write_text(json.dumps(f))


def wanted() -> list[dict]:
    """Matches with a demo on disk and flagged rounds still without a clip, newest first."""
    out, fails = [], _fails()
    for p in sorted(MATCHES.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            m = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        flags = {f["tick"]: f for f in m.get("flagged_rounds") or []}  # one clip per flag tick
        todo = [(t, start_tick(f)) for t, f in sorted(flags.items()) if not (CLIPS / p.stem / f"{t}.mkv").exists() or (CLIPS / p.stem / f"{t}.rough").exists()]
        dem = DEMOS / f"{p.stem}.dem"
        if todo and dem.is_file() and fails.get(p.stem, 0) < MAX_TRIES:
            out.append({"id": p.stem, "dem": dem, "name": re.sub(r'["\\;\n]', "", m.get("name") or ""), "clips": todo})
    first = clipstatus.priority()  # the app's "Record now" match leads
    return sorted(out, key=lambda m: m["id"] != first)


class Job:
    """One launch of the clip CS2, playing the matches' demos one after the other."""

    def __init__(self, io: Io, cs2: Path, speed: int = clipcut.SPEED):
        self.io, self.cs2, self.speed = io, cs2, speed
        self.game = cs2 / "game"
        self.cfg = self.game / "csgo" / "cfg"
        self.con = self.game / "csgo" / "console.log"
        self.log, self.sess = WORK / "gamescope.log", WORK / "session.mkv"
        self.gs = self.gst = self.ff = None
        self.display, self.mark, self.t0 = "", 0, 0.0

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
        end = self.io.now() + timeout
        while self.io.now() < end:
            if v := fn():
                return v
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
        WORK.mkdir(parents=True, exist_ok=True)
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
        self.display = self.wait(self._display, 150, "nested display")
        self.io.run(RENICE + cs2procs.clip(), check=False, capture_output=True)  # until the shield skips it
        self.wait(self._skipped, 90, "demo", 0.2)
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
        write_cfgs(self.cfg, m)
        (self.cfg / "cs2coachplay.cfg").write_text(f"playdemo {m['dem']}\n")
        self.key("F6", 0)
        self.wait(self._skipped, 90, "demo", 0.2)

    def record(self, m: dict, marks: list[tuple[int, float]]) -> None:
        """Play each clip's window once at SPEED x; marks gets (flag tick, seconds into the session it starts)."""
        for i, (tick, start) in enumerate(m["clips"]):
            (self.cfg / "cs2coachgo.cfg").write_text(
                f"demo_pause\ndemo_timescale {self.speed}\ndemo_gototick {start}\n")
            self.key("F9", 0)
            self.wait(lambda: self._skipped(start), 60, "skip", 0.05)
            if i == 0:
                self.key("F11")  # demo bar off, only his HUD
            self.key("F10", 0)  # first person (gototick drops it) and resume
            marks.append((tick, self.io.now() - self.t0 + PAD))
            # the next goto must not come before the window's end (PAD + CLIP / SPEED), only the last needs a tail
            self.nap(clipcut.CLIP / self.speed + (TAIL if i == len(m["clips"]) - 1 else 0), 0.1)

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


def run_batch(io: Io, todo: list[dict], cs2: Path, speed: int = clipcut.SPEED) -> tuple[int, int]:
    """Record every match's missing clips on one launch at `speed` x, cut them all at once and drop the jumpy
    ones; (the clips kept, the clips dropped)."""
    job, snap, got, started = Job(io, cs2, speed), snapshot(), [], False
    try:
        for i, m in enumerate(todo):
            if i and (why := refuse()):
                print(f"clips: stopped, {why}")
                break
            try:
                if i:
                    job.switch(m)
                else:
                    write_cfgs(job.cfg, m)
                    job.launch()
                    started = True
                    job.start_rec(job.up())
                got.append((m, marks := []))
                job.record(m, marks)
            except Yield:
                raise
            except Exception as e:  # noqa: BLE001 - a dead gamescope, a missing tool: no more clips this time
                print(f"clips: {m['id']}: no clips, {type(e).__name__}: {e}")
                clipstatus.note(m["id"], f"no clips, {e}")
                _bump(m["id"])
                break
        if started and job.ff:
            job.stop_rec()
    finally:
        job.close()
        for n in CFGS:
            (job.cfg / f"{n}.cfg").unlink(missing_ok=True)
        restore(snap)
    cuts = [(off, CLIPS / m["id"] / f"{tick}.mkv") for m, marks in got for tick, off in marks]
    kept, rough = clipcut.finish(io.popen, job.sess, cuts, speed)
    for m, marks in got:
        files = [CLIPS / m["id"] / f"{t}.mkv" for t, _ in marks]
        n, bad = sum(f in kept for f in files), sum(f in rough for f in files)
        print(f"clips: {m['id']}: {n} of {len(m['clips'])} clips at {speed}x" + (f", {bad} too jumpy" if bad else ""))
        clipstatus.note(m["id"], f"{n} of {len(m['clips'])} clips" + (f", {bad} too jumpy" if bad else ""))
        _bump(m["id"], None if (bad and speed == 1) or not (n or bad) else 0)
    return len(kept), len(rough)


def _term(*_) -> None:
    raise SystemExit(143)  # systemctl stop: unwind through run_batch's finally (kill CS2, restore his files)


def main(io: Io | None = None) -> int:
    io = io or Io()
    signal.signal(signal.SIGTERM, _term)
    cs2 = cs2_dir()
    todo = wanted()
    if not todo or not cs2 or not (cs2.parent / "SteamLinuxRuntime_sniper").is_dir():
        clipstatus.note_pass("nothing to record" if not todo else "no CS2 install")
        return 0
    if why := refuse():
        print(f"clips: skipped, {why}")
        clipstatus.note_pass(f"aside, {why}")
        return 0
    if not cliplock.take():
        print("clips: skipped, another recorder runs")
        clipstatus.note_pass("another recorder runs")
        return 0
    try:
        for speed in clipcut.LADDER:  # a jumpy clip is recorded again, slower, on a quiet machine
            clipwait.calm(io)
            if not run_batch(io, todo, cs2, speed)[1] or not (todo := wanted()):
                break
        clipstatus.note_pass("recorded")
    except Yield as e:
        print(f"clips: {e}, left for later")
        clipstatus.note_pass(f"stopped, {e}")
    except Exception as e:  # noqa: BLE001 - a missing tool, a stuck recorder: no clips this time
        print(f"clips: no clips, {type(e).__name__}: {e}")
        clipstatus.note(todo[0]["id"], f"no clips, {e}")
        clipstatus.note_pass(f"failed, {e}")
        _bump(todo[0]["id"])
    finally:
        cliplock.drop()
        clipstatus.clear_priority()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
