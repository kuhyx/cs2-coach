"""coach.roundclips with everything faked: processes, clock, xdotool, ffmpeg, the console log."""
from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from coach import clipuser, clipwait, practice, roundclips as R


class Proc:
    def __init__(self, rc=None, pid=4242, wait_rc=0, err=b""):
        self.rc, self.pid, self.sent, self.killed, self.wait_rc, self.err = rc, pid, [], False, wait_rc, err
        self.stdout = NS(close=lambda: None)

    def poll(self):
        return self.rc

    def kill(self):
        self.killed, self.rc = True, -9

    def send_signal(self, s):
        self.sent.append(s)

    def wait(self, timeout=None):
        return self.wait_rc

    def communicate(self):
        return None, self.err


class World:
    """The fake machine: a clock the sleeps advance, the calls made, his and the clip's cs2 pids."""

    def __init__(self, tmp: Path):
        self.t, self.calls, self.his, self.clip, self.launched = 0.0, [], [], [], False
        self.cs2 = tmp / "steam" / "steamapps" / "common" / "Counter-Strike Global Offensive"
        (self.cs2 / "game" / "csgo" / "cfg").mkdir(parents=True)
        (self.cs2.parent / "SteamLinuxRuntime_sniper").mkdir()
        self.proc = tmp / "proc"
        self.display, self.ffmpeg_ok, self.gs_rc = ":7", True, None
        self.procs, self.killed, self.cuts = [], [], []
        self.speed, self.smooth_to = 0, 99  # the last cut's speed; clips cut faster than smooth_to are jumpy
        self.io = R.Io(run=self.run, popen=self.popen, now=lambda: self.t, sleep=self.sleep,
                       kill=lambda pid, sig: self.killed.append((pid, sig)), killpg=self.killpg, proc=self.proc)

    def sleep(self, s):
        self.t += s
        if self.launched and self.t > 5 and not self.clip:  # the instance comes up
            self.clip = ["77"]
            (self.proc / "77").mkdir(parents=True, exist_ok=True)
            (self.proc / "77" / "environ").write_bytes(b"A=1\0DISPLAY=" + self.display.encode() + b"\0")
        con = self.cs2 / "game" / "csgo" / "console.log"
        if self.launched and self.t > 8 and not con.exists():  # the demo played
            con.write_text("x\n[Demo] Demo Skipping finished at tick 0\n")

    def run(self, cmd, **kw):
        self.calls.append((cmd, kw.get("env", {}).get("DISPLAY")))
        if cmd[0] == "xdotool":  # the game answers a goto with its log line, a playdemo with a load
            cfg = self.cs2 / "game" / "csgo" / "cfg"
            tick = {"F9": lambda: re.search(r"gototick (\d+)", (cfg / "cs2coachgo.cfg").read_text())[1],
                    "F6": lambda: "183"}.get(cmd[2], lambda: "")()
            if tick:
                with (cfg.parent / "console.log").open("a") as f:
                    f.write(f"[Demo] Demo Skipping finished at tick {tick}\n")
        return NS(returncode=0)

    def popen(self, cmd, **kw):
        if "mpdecimate=hi=200:lo=100:frac=0.1" in cmd:  # the distinct frame count of a clip
            n = 100 if self.speed > self.smooth_to else 240
            return Proc(err=f"frame=  {n} fps=0.0 q=-0.0 Lsize=N/A\n".encode())
        if "-ss" in cmd:  # a cut: write its output file (last argument)
            self.speed = int(re.search(r"setpts=(\d+)", " ".join(cmd))[1])
            if self.ffmpeg_ok:
                Path(cmd[-1]).write_bytes(b"clip")
            self.cuts.append(cmd)
            return Proc(wait_rc=0 if self.ffmpeg_ok else 1)
        p = Proc(self.gs_rc if "gamescope" in cmd else None)
        if "gamescope" in cmd:
            self.launched = True
            kw["stdout"].write(b"[gamescope] pipewire: stream available on node ID: 90\n")
        self.procs.append((cmd, p))
        return p

    def killpg(self, pid, sig):
        self.killed.append(("pg", pid, sig))
        self.clip, self.launched = [], False
        (self.cs2 / "game" / "csgo" / "console.log").unlink(missing_ok=True)  # the next launch writes a new one

    @property
    def keys(self):
        return [c[0][2] for c in self.calls if c[0][0] == "xdotool"]


@pytest.fixture
def w(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> World:
    world = World(tmp_path)
    monkeypatch.setattr(R.cs2procs, "his", lambda: world.his)
    monkeypatch.setattr(R.cs2procs, "clip", lambda: world.clip)
    monkeypatch.setattr(R, "MATCHES", tmp_path / "matches")
    monkeypatch.setattr(R, "DEMOS", tmp_path / "demos")
    monkeypatch.setattr(R, "cs2_dir", lambda: world.cs2)
    monkeypatch.setattr(clipuser, "steamid64", lambda: "76561198009649542")
    monkeypatch.setattr(clipuser, "steam_root", lambda: tmp_path / "steam")
    monkeypatch.setattr(practice, "ACTIVE", tmp_path / "active.json")
    monkeypatch.setattr(practice, "DATA", tmp_path / "data")
    monkeypatch.setattr(clipwait, "PROC", world.proc)
    monkeypatch.setattr(clipwait, "LOCKS", tmp_path / "locks")
    (tmp_path / "matches").mkdir()
    (tmp_path / "demos").mkdir()
    return world


def match(tmp: Path, mid="m1", flags=None, dem=True, name="kuhy") -> None:
    flags = [{"tick": 1000}, {"tick": 5000, "death_tick": 5400}, {"tick": 1000}] if flags is None else flags
    (tmp / "matches" / f"{mid}.json").write_text(json.dumps({"name": name, "flagged_rounds": flags}))
    if dem:
        (tmp / "demos" / f"{mid}.dem").write_text("d")


def test_clip_url_and_window(tmp_path: Path) -> None:
    f = R.CLIPS / "m1" / "9.mkv"
    f.parent.mkdir(parents=True)
    f.write_bytes(b"x")
    assert R.clip_file("m1", 9) == f and R.clip_url("m1", {"tick": 9}) == "/api/clip/m1/9"
    assert R.clip_url("m1", {"tick": 8}) is None and R.clip_file("..", 9) is None and R.clip_file("m1", "x") is None
    assert R.start_tick({"tick": 1000}) == 1000 + 320 - 384 and R.start_tick({"tick": 10}) == 0
    assert R.start_tick({"tick": 5000, "death_tick": 6000}) == 6000 - 384


def test_wanted_dedupes_and_skips(w: World, tmp_path: Path) -> None:
    match(tmp_path)
    match(tmp_path, "nodem", dem=False)
    match(tmp_path, "done", [{"tick": 7}])
    match(tmp_path, "failed", [{"tick": 7}])
    match(tmp_path, "noflags", [])
    (tmp_path / "matches" / "bad.json").write_text("{")
    (R.CLIPS / "done").mkdir(parents=True)
    (R.CLIPS / "done" / "7.mkv").write_text("x")
    R._bump("failed", R.MAX_TRIES)
    R.clipstatus.note("failed", "no clips, Gone: no nested display in 150 s")  # tried just now: benched for hours
    got = R.wanted()
    assert [(m["id"], m["name"], m["clips"]) for m in got] == [("m1", "kuhy", [(1000, 936), (5000, 5016)])]
    match(tmp_path, "q", [{"tick": 1}], name='a"b;c')
    assert [m["name"] for m in R.wanted() if m["id"] == "q"] == ["abc"]
    R._bump("m1")
    R._bump("m1")
    assert R._fails()["m1"] == 2
    R._bump("m1", 0)
    assert R._fails()["m1"] == 0


def test_timeouts_and_odd_proc_files(w: World, tmp_path: Path) -> None:
    job = R.Job(w.io, w.cs2)
    job.gs = Proc()
    with pytest.raises(R.Gone, match="no demo"):
        job.wait(lambda: False, 3, "demo")
    assert job._display() == ""  # no clip instance
    w.clip = ["1", "2", "3"]
    (w.proc / "2").mkdir(parents=True)
    (w.proc / "2" / "environ").write_bytes(b"DISPLAY=:0\0")
    (w.proc / "3").mkdir()
    (w.proc / "3" / "environ").write_bytes(b"DISPLAY=:9\0")
    assert job._display() == ":9"  # 1 has no environ, 2 is his desktop
    R.WORK.mkdir(parents=True)
    job.log.write_text("nothing yet")
    assert job._node() == "" and not job._skipped()  # no console log yet
    job.log.write_text("stream available on node ID: 31")
    assert job._node() == "31"


def test_skipped_reads_the_log_from_the_mark(w: World) -> None:
    job = R.Job(w.io, w.cs2)
    job.con.write_text("old Demo Skipping finished at tick 7\n")
    assert job._skipped() and job._skipped(7) and not job._skipped(8)  # a load: any tick; a goto: that tick
    job.mark = len(job.con.read_bytes())
    assert not job._skipped() and not job._skipped(7)  # the old line is before the mark
    job.con.write_text("Demo Skipping finished at tick 71\n")  # the log restarted, shorter than the mark
    job.mark = 10**6
    assert job._skipped() and job._skipped(71) and not job._skipped(7)  # tick 7 is not tick 71


def test_key_marks_the_log_and_never_types_into_his_desktop(w: World) -> None:
    job = R.Job(w.io, w.cs2)
    job.gs = Proc()
    for display in (":0", ""):
        job.display = display
        with pytest.raises(R.Gone, match="no nested display"):
            job.key("F7")
    assert w.keys == []
    job.display = ":7"
    job.key("F6")  # no console log yet: the mark is 0, the load line comes after
    assert job.mark == 0 and job._skipped(183) and w.keys == ["F6"]
    job.key("F10", 0)
    assert job.mark == len(job.con.read_bytes()) and not job._skipped()
    assert {c[1] for c in w.calls} == {":7"}


def test_switch_plays_the_next_demo_on_the_same_launch(w: World, tmp_path: Path) -> None:
    match(tmp_path, "b", [{"tick": 1000}])
    job = R.Job(w.io, w.cs2)
    job.gs, job.display = Proc(), ":7"
    job.switch(R.wanted()[0])
    cfg = w.cs2 / "game" / "csgo" / "cfg"
    assert (cfg / "cs2coachplay.cfg").read_text() == f"playdemo {tmp_path}/demos/b.dem\n"
    assert 'spec_player "kuhy"' in (cfg / "cs2coachspec.cfg").read_text() and w.keys == ["F6"]


def test_record_goes_to_each_start_tick_and_marks_the_session(w: World, tmp_path: Path) -> None:
    match(tmp_path)
    job = R.Job(w.io, w.cs2, 2)
    job.gs, job.display, job.t0 = Proc(), ":7", 0.0
    marks: list = []
    job.record(R.wanted()[0], marks)
    cfg = w.cs2 / "game" / "csgo" / "cfg"
    assert w.keys == ["F9", "F11", "F10", "F9", "F10"]  # the demo bar goes off once per match
    assert "demo_timescale 2\ndemo_gototick 5016\n" in (cfg / "cs2coachgo.cfg").read_text()
    assert [t for t, _ in marks] == [1000, 5000]
    assert marks[0][1] < marks[1][1] and marks[1][1] - marks[0][1] >= R.clipcut.CLIP / 2


def test_close_survives_lost_processes(w: World) -> None:
    job = R.Job(w.io, w.cs2)
    job.gst, job.ff = Proc(), Proc(rc=0)
    job.gs = Proc()
    w.io.killpg = lambda *a: (_ for _ in ()).throw(ProcessLookupError())
    w.io.kill = lambda *a: (_ for _ in ()).throw(ProcessLookupError())
    w.clip = ["5"]  # never dies
    job.close()
    assert job.gst.killed and not job.ff.killed and w.t == 5.0
    R.Job(w.io, w.cs2).close()  # nothing was started
