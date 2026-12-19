"""POV clips of his flagged rounds, recorded from the demo by a hidden headless CS2 (kuhy, 2026-12-19:
"make it so it can do it even when I am at pc without intervening with my work and not waiting me").

The clip CS2 runs inside `gamescope --backend headless` (its own Xwayland and PipeWire node, nothing
on :0), niced to 19, started as `+exec cs2coachclip` so coach.cs2procs / the shield tell it from his.
Keys go by xdotool to that nested DISPLAY only (read from the CS2 process, never empty, never :0):
the launch cfg plays the demo and binds F7 resume, F8 pause, F9 goto, F10 first person, F11 demo bar.
One gst -> ffmpeg consumer records the whole launch (a second PipeWire consumer crashed gamescope),
then each clip is cut from it, 6 s before his death to 2 s after, into reports/clips/<id>/<tick>.mkv.

It never runs while his CS2 or a drill session is up and stops at once, leaving nothing, when he
starts CS2 meanwhile. data/clips.lock (coach.cliplock) makes the GSI receiver ignore the instance's
posts. The instance is SIGKILLed so CS2 never rewrites his userdata, whose files are restored anyway."""
from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from coach import cliplock, cs2procs, practice
from coach.paths import DEMOS, MATCHES, REPORTS, cs2_dir, main_root, steam_root, steamid64

ID = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")
CLIPS = REPORTS / "clips"
WORK = main_root() / "data" / "clips"  # session.mkv, gamescope.log, fails.json
TPS, BEFORE, AFTER, DEATH_LAG = 64, 6, 2, 320  # the flag is 5 s (320 ticks) before the death
PAD = -0.5  # with 0 (2026-12-19 19:12 run) his death showed at 5.43-5.6 s in 11 of 14 clips, not 6.0
MAX_TRIES = 3  # failed launches per match before it is left alone
ACCOUNT = 76561197960265728  # steamid64 - this = the userdata folder
CFGS = ("cs2coachclip", "cs2coachbind", "cs2coachgo", "cs2coachspec")
BINDS = {"F9": "exec cs2coachgo", "F10": "exec cs2coachspec", "F11": "demoui", "F8": "demo_pause",
         "F7": "demo_resume"}
RENICE = ["renice", "-n", "19", "-p"]


class Gone(Exception):
    """The clip instance died or never came up: no clip this time."""


class Yield(Gone):
    """His own CS2 started: kill ours, leave everything, try later."""


@dataclass
class Io:
    run: Callable = subprocess.run
    popen: Callable = subprocess.Popen
    now: Callable = time.monotonic
    sleep: Callable = time.sleep
    kill: Callable = os.kill
    killpg: Callable = os.killpg
    proc: Path = Path("/proc")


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
        todo = [(t, start_tick(f)) for t, f in sorted(flags.items()) if not (CLIPS / p.stem / f"{t}.mkv").exists()]
        dem = DEMOS / f"{p.stem}.dem"
        if todo and dem.is_file() and fails.get(p.stem, 0) < MAX_TRIES:
            out.append({"id": p.stem, "dem": dem, "name": re.sub(r'["\\;\n]', "", m.get("name") or ""), "clips": todo})
    return out


def snapshot() -> dict[Path, bytes]:
    """His CS2 userdata settings (local/cfg and remote), to put back whatever our CS2 touched."""
    sid, root = steamid64(), steam_root()
    if not (sid and root):
        return {}
    base = root / "userdata" / str(int(sid) - ACCOUNT) / "730"
    return {f: f.read_bytes() for d in (base / "local" / "cfg", base / "remote") if d.is_dir()
            for f in d.iterdir() if f.is_file()}


def restore(snap: dict[Path, bytes]) -> None:
    if cs2procs.his():  # his game owns them now
        return
    for f, b in snap.items():
        if not f.is_file() or f.read_bytes() != b:
            f.write_bytes(b)


def write_cfgs(cfg: Path, m: dict) -> None:
    keys = "".join(f"bind {k} \"{v}\"\n" for k, v in BINDS.items())
    (cfg / "cs2coachclip.cfg").write_text(f"playdemo {m['dem']}\nexec cs2coachbind\n")
    (cfg / "cs2coachbind.cfg").write_text(keys)
    (cfg / "cs2coachspec.cfg").write_text(f"spec_mode 2\nspec_player \"{m['name']}\"\n")


class Job:
    """One launch of the clip CS2 playing one demo."""

    def __init__(self, io: Io, m: dict, cs2: Path):
        self.io, self.m, self.cs2 = io, m, cs2
        self.game = cs2 / "game"
        self.cfg = self.game / "csgo" / "cfg"
        self.log, self.sess = WORK / "gamescope.log", WORK / "session.mkv"
        self.gs = self.gst = self.ff = None
        self.display, self.mark, self.t0 = "", 0, 0.0

    def check(self) -> None:
        if cs2procs.his():
            raise Yield("his CS2 started")
        if self.gs.poll() is not None:
            raise Gone("gamescope exited")

    def nap(self, s: float) -> None:
        """Sleep s seconds in steps of 1 s, giving up the moment the instance is gone or he plays."""
        end = self.io.now() + s
        while True:
            self.check()
            left = end - self.io.now()
            if left <= 0:
                return
            self.io.sleep(min(1.0, left))

    def wait(self, fn: Callable, timeout: float, what: str):
        end = self.io.now() + timeout
        while self.io.now() < end:
            if v := fn():
                return v
            self.nap(1)
        raise Gone(f"no {what} in {timeout:.0f} s")

    def key(self, k: str) -> None:
        if not self.display or self.display == ":0":  # never his desktop
            raise Gone("no nested display")
        self.io.run(["xdotool", "key", k], env={**os.environ, "DISPLAY": self.display}, check=False,
                    capture_output=True, timeout=10)
        self.nap(0.5)

    def launch(self) -> None:
        WORK.mkdir(parents=True, exist_ok=True)
        con = self.game / "csgo" / "console.log"
        self.mark = con.stat().st_size if con.exists() else 0
        entry = self.cs2.parent / "SteamLinuxRuntime_sniper" / "_v2-entry-point"
        cmd = ["nice", "-n", "19", "gamescope", "--backend", "headless", "-W", "1280", "-H", "720", "-w", "1280",
               "-h", "720", "-r", "60", "-f", "--", str(entry), "--verb=waitforexitandrun", "--",
               str(self.game / "cs2.sh"), "-steam", "-novid", "-nosound", "-insecure", "-console", "-condebug",
               "+fps_max", "60", "+exec", "cs2coachclip"]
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

    def _demo_up(self) -> bool:
        try:
            b = (self.game / "csgo" / "console.log").read_bytes()
        except OSError:
            return False
        return b"Demo Skipping finished" in (b[self.mark:] if len(b) >= self.mark else b)

    def up(self) -> str:
        """Wait for the instance, the demo and the PipeWire node; renice it; returns the node id."""
        self.display = self.wait(self._display, 150, "nested display")
        self.io.run(RENICE + cs2procs.clip(), check=False, capture_output=True)  # until the shield skips it
        self.wait(self._demo_up, 90, "demo")
        return self.wait(self._node, 30, "pipewire node")

    def start_rec(self, node: str) -> None:
        nice = ["nice", "-n", "19"]
        gst = nice + ["gst-launch-1.0", "-q", "pipewiresrc", f"path={node}", "do-timestamp=true", "!", "videorate",
                      "!", "video/x-raw,framerate=30/1", "!", "videoconvert", "!", "video/x-raw,format=I420", "!",
                      "fdsink", "fd=1"]
        ff = nice + ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", "1280x720",
                     "-r", "30", "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-g", "30",
                     str(self.sess)]
        self.gst = self.io.popen(gst, stdout=subprocess.PIPE)
        self.ff = self.io.popen(ff, stdin=self.gst.stdout)
        self.gst.stdout.close()
        self.t0 = self.io.now()

    def record(self) -> list[tuple[int, float]]:
        """Play each clip's window once; (flag tick, seconds into the session where it starts)."""
        marks = []
        for i, (tick, start) in enumerate(self.m["clips"]):
            (self.cfg / "cs2coachgo.cfg").write_text(f"demo_gototick {start}\n")
            self.key("F8")
            self.key("F9")
            self.nap(4)
            self.key("F10")  # gototick drops the first-person view
            self.nap(1)
            if i == 0:
                self.key("F11")  # demo bar off, only his HUD
            self.key("F7")
            marks.append((tick, self.io.now() - self.t0 + PAD))
            self.nap(BEFORE + AFTER)
            self.key("F8")
        return marks

    def stop_rec(self) -> None:
        self.gst.send_signal(signal.SIGINT)
        self.io.sleep(3)
        self.ff.wait(timeout=30)

    def cut(self, marks: list[tuple[int, float]]) -> int:
        n = 0
        for tick, off in marks:
            dst = CLIPS / self.m["id"] / f"{tick}.mkv"
            dst.parent.mkdir(parents=True, exist_ok=True)
            tmp = dst.with_name(dst.name + ".part")
            r = self.io.run(["nice", "-n", "19", "ffmpeg", "-y", "-loglevel", "error", "-ss", f"{off:.2f}", "-t",
                             str(BEFORE + AFTER), "-i", str(self.sess), "-c:v", "libx264", "-preset", "veryfast",
                             "-crf", "23", "-an", "-f", "matroska", str(tmp)], check=False, capture_output=True)
            if r.returncode == 0 and tmp.is_file() and tmp.stat().st_size:
                tmp.replace(dst)
                n += 1
            else:
                tmp.unlink(missing_ok=True)
        self.sess.unlink(missing_ok=True)
        return n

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
        for _ in range(10):
            if not cs2procs.clip():
                return
            self.io.sleep(0.5)


def run_match(io: Io, m: dict, cs2: Path) -> int:
    """Record one match's missing clips on one launch; the number written."""
    job, snap = Job(io, m, cs2), snapshot()
    try:
        write_cfgs(job.cfg, m)
        job.launch()
        job.start_rec(job.up())
        marks = job.record()
        job.stop_rec()
        return job.cut(marks)
    finally:
        job.close()
        for n in CFGS:
            (job.cfg / f"{n}.cfg").unlink(missing_ok=True)
        restore(snap)


def refuse() -> str:
    if cs2procs.his():
        return "his CS2 is running"
    if practice.ACTIVE.exists():
        return "a drill session is active"
    return ""


def main(io: Io | None = None) -> int:
    io = io or Io()
    cs2 = cs2_dir()
    todo = wanted()
    if not todo or not cs2 or not (cs2.parent / "SteamLinuxRuntime_sniper").is_dir():
        return 0
    if why := refuse():
        print(f"clips: skipped, {why}")
        return 0
    if not cliplock.take():
        print("clips: skipped, another recorder runs")
        return 0
    try:
        for m in todo:
            if why := refuse():
                print(f"clips: stopped, {why}")
                break
            try:
                n = run_match(io, m, cs2)
            except Yield as e:
                print(f"clips: {m['id']}: {e}, left for later")
                break
            except Exception as e:  # noqa: BLE001 - a dead gamescope, a missing tool: no clip this time
                print(f"clips: {m['id']}: no clips, {type(e).__name__}: {e}")
                _bump(m["id"])
                continue
            print(f"clips: {m['id']}: {n} of {len(m['clips'])} clips")
            _bump(m["id"], 0 if n else None)
    finally:
        cliplock.drop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
