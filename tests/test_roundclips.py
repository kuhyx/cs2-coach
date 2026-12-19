"""coach.roundclips with everything faked: processes, clock, xdotool, ffmpeg, his Steam folder."""
from __future__ import annotations

import json
import os
import signal
import subprocess
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from coach import cliplock, practice, roundclips as R


class Proc:
    def __init__(self, rc=None, pid=4242):
        self.rc, self.pid, self.sent, self.killed = rc, pid, [], False
        self.stdout = NS(close=lambda: None)

    def poll(self):
        return self.rc

    def kill(self):
        self.killed, self.rc = True, -9

    def send_signal(self, s):
        self.sent.append(s)

    def wait(self, timeout=None):
        return 0


class World:
    """The fake machine: a clock the sleeps advance, the calls made, his and the clip's cs2 pids."""

    def __init__(self, tmp: Path):
        self.t, self.calls, self.his, self.clip = 0.0, [], [], []
        self.cs2 = tmp / "steam" / "steamapps" / "common" / "Counter-Strike Global Offensive"
        (self.cs2 / "game" / "csgo" / "cfg").mkdir(parents=True)
        (self.cs2.parent / "SteamLinuxRuntime_sniper").mkdir()
        self.proc = tmp / "proc"
        self.display, self.ffmpeg_ok, self.gs_rc = ":7", True, None
        self.procs, self.killed = [], []
        self.io = R.Io(run=self.run, popen=self.popen, now=lambda: self.t, sleep=self.sleep,
                       kill=lambda pid, sig: self.killed.append((pid, sig)), killpg=self.killpg, proc=self.proc)

    def sleep(self, s):
        self.t += s
        if self.t > 5 and not self.clip:  # the instance comes up
            self.clip = ["77"]
            (self.proc / "77").mkdir(parents=True, exist_ok=True)
            (self.proc / "77" / "environ").write_bytes(b"A=1\0DISPLAY=" + self.display.encode() + b"\0")
        if self.t > 8:  # the demo played
            (self.cs2 / "game" / "csgo" / "console.log").write_text("x\n[Demo] Demo Skipping finished at tick 0\n")

    def run(self, cmd, **kw):
        self.calls.append((cmd, kw.get("env", {}).get("DISPLAY")))
        if cmd[0] == "nice":  # the ffmpeg cut: write its output file (last argument)
            if self.ffmpeg_ok:
                Path(cmd[-1]).write_bytes(b"clip")
            return NS(returncode=0 if self.ffmpeg_ok else 1)
        return NS(returncode=0)

    def popen(self, cmd, **kw):
        p = Proc(self.gs_rc if "gamescope" in cmd else None)
        if "gamescope" in cmd:
            kw["stdout"].write(b"[gamescope] pipewire: stream available on node ID: 90\n")
        self.procs.append((cmd, p))
        return p

    def killpg(self, pid, sig):
        self.killed.append(("pg", pid, sig))
        self.clip = []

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
    monkeypatch.setattr(R, "steamid64", lambda: "76561198009649542")
    monkeypatch.setattr(R, "steam_root", lambda: tmp_path / "steam")
    monkeypatch.setattr(practice, "ACTIVE", tmp_path / "active.json")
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
    got = R.wanted()
    assert [(m["id"], m["name"], m["clips"]) for m in got] == [("m1", "kuhy", [(1000, 936), (5000, 5016)])]
    match(tmp_path, "q", [{"tick": 1}], name='a"b;c')
    assert [m["name"] for m in R.wanted() if m["id"] == "q"] == ["abc"]
    R._bump("m1")
    R._bump("m1")
    assert R._fails()["m1"] == 2
    R._bump("m1", 0)
    assert R._fails()["m1"] == 0


def test_snapshot_restore(w: World, tmp_path: Path) -> None:
    base = tmp_path / "steam" / "userdata" / "49383814" / "730"
    (base / "local" / "cfg").mkdir(parents=True)
    (base / "remote").mkdir()
    (base / "local" / "cfg" / "a.vcfg").write_text("one")
    (base / "local" / "cfg" / "dir").mkdir()
    (base / "remote" / "b.vcfg").write_text("two")
    snap = R.snapshot()
    assert sorted(f.name for f in snap) == ["a.vcfg", "b.vcfg"]
    (base / "local" / "cfg" / "a.vcfg").write_text("changed")
    (base / "remote" / "b.vcfg").unlink()
    w.his = ["5"]
    R.restore(snap)  # his CS2 runs: not touched
    assert (base / "local" / "cfg" / "a.vcfg").read_text() == "changed"
    w.his = []
    R.restore(snap)
    assert (base / "local" / "cfg" / "a.vcfg").read_text() == "one" and (base / "remote" / "b.vcfg").read_text() == "two"
    R.restore(snap)  # nothing changed: nothing written
    assert R.snapshot().keys() == snap.keys()


def test_snapshot_without_steam(w: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(R, "steamid64", lambda: None)
    assert R.snapshot() == {}


def test_run_match_records_cuts_and_cleans_up(w: World, tmp_path: Path) -> None:
    match(tmp_path)
    base = tmp_path / "steam" / "userdata" / "49383814" / "730" / "remote"
    base.mkdir(parents=True)
    (base / "keys.vcfg").write_text("mine")
    cfg = w.cs2 / "game" / "csgo" / "cfg"
    (cfg / "autoexec.cfg").write_text("his")
    m = R.wanted()[0]
    seen = {}
    orig = w.popen

    def popen(cmd, **kw):  # the cfgs exist while the game runs; CS2 rewrites his keys on its way
        p = orig(cmd, **kw)
        if "gamescope" in cmd:
            seen["clipcfg"] = (cfg / "cs2coachclip.cfg").read_text()
            seen["bind"] = (cfg / "cs2coachbind.cfg").read_text()
            seen["spec"] = (cfg / "cs2coachspec.cfg").read_text()
            (base / "keys.vcfg").write_text("clip binds")
        return p

    w.io.popen = popen
    assert R.run_match(w.io, m, w.cs2) == 2
    assert seen["clipcfg"] == f"playdemo {tmp_path}/demos/m1.dem\nexec cs2coachbind\n"
    assert 'bind F9 "exec cs2coachgo"' in seen["bind"] and 'spec_player "kuhy"' in seen["spec"]
    assert [n for n in os.listdir(cfg)] == ["autoexec.cfg"]  # ours deleted, his stay
    assert (base / "keys.vcfg").read_text() == "mine"
    assert (R.CLIPS / "m1" / "1000.mkv").read_bytes() == b"clip" and (R.CLIPS / "m1" / "5000.mkv").exists()
    assert not list((R.CLIPS / "m1").glob("*.part")) and not R.WORK.joinpath("session.mkv").exists()
    # F8 F9 .. F10 .. F11 (first clip only) F7 .. F8, per clip; xdotool only ever on the nested display
    assert w.keys == ["F8", "F9", "F10", "F11", "F7", "F8", "F8", "F9", "F10", "F7", "F8"]
    assert {c[1] for c in w.calls if c[0][0] == "xdotool"} == {":7"}
    gs = next(c for c, p in w.procs if "gamescope" in c)
    assert gs[:3] == ["nice", "-n", "19"] and "+exec" in gs and gs[-1] == "cs2coachclip" and "headless" in gs
    gst = next(p for c, p in w.procs if "gst-launch-1.0" in c)
    assert gst.sent == [signal.SIGINT] and "path=90" in next(c for c, p in w.procs if "gst-launch-1.0" in c)
    cuts = [c[0] for c in w.calls if c[0][0] == "nice"]
    assert cuts[0][cuts[0].index("-t") + 1] == "8" and ("pg", 4242, signal.SIGKILL) in w.killed
    assert (["renice", "-n", "19", "-p", "77"], None) in w.calls


def test_failed_cut_leaves_no_clip(w: World, tmp_path: Path) -> None:
    match(tmp_path)
    w.ffmpeg_ok = False
    assert R.run_match(w.io, R.wanted()[0], w.cs2) == 0
    assert not list((R.CLIPS / "m1").glob("*"))


@pytest.mark.parametrize("display", [":0", ""])
def test_never_types_into_his_desktop(w: World, tmp_path: Path, display: str) -> None:
    match(tmp_path)
    w.display = display
    with pytest.raises(R.Gone):  # never found: no nested display
        R.run_match(w.io, R.wanted()[0], w.cs2)
    assert w.keys == []
    job = R.Job(w.io, {}, w.cs2)
    job.display = display
    with pytest.raises(R.Gone):
        job.key("F7")


def test_dead_gamescope_is_gone(w: World, tmp_path: Path) -> None:
    match(tmp_path)
    w.gs_rc = 1
    with pytest.raises(R.Gone, match="gamescope exited"):
        R.run_match(w.io, R.wanted()[0], w.cs2)
    assert not (w.cs2 / "game" / "csgo" / "cfg" / "cs2coachclip.cfg").exists()


def test_his_cs2_ends_the_run_at_once(w: World, tmp_path: Path) -> None:
    match(tmp_path)
    orig = w.sleep

    def sleep(s):
        orig(s)
        if w.keys.count("F7") == 1:
            w.his = ["999"]

    w.io.sleep = sleep
    with pytest.raises(R.Yield):
        R.run_match(w.io, R.wanted()[0], w.cs2)
    assert not (R.CLIPS / "m1").exists() and w.killed  # nothing cut, ours killed


def test_timeouts_and_odd_proc_files(w: World, tmp_path: Path) -> None:
    job = R.Job(w.io, {}, w.cs2)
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
    assert job._node() == "" and not job._demo_up()
    con = w.cs2 / "game" / "csgo" / "console.log"
    con.write_text("old Demo Skipping finished\n")
    job.mark = 4
    assert job._demo_up()
    job.mark = 10**6  # the log was started over, shorter than before
    assert job._demo_up()
    con.write_text("old Demo Skipping finished\n")
    job.mark = len(con.read_bytes())
    assert not job._demo_up()


def test_close_survives_lost_processes(w: World) -> None:
    job = R.Job(w.io, {}, w.cs2)
    job.gst, job.ff = Proc(), Proc(rc=0)
    job.gs = Proc()
    w.io.killpg = lambda *a: (_ for _ in ()).throw(ProcessLookupError())
    w.io.kill = lambda *a: (_ for _ in ()).throw(ProcessLookupError())
    w.clip = ["5"]  # never dies
    job.close()
    assert job.gst.killed and not job.ff.killed and w.t == 5.0
    R.Job(w.io, {}, w.cs2).close()  # nothing was started


def test_main_paths(w: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    assert R.main(w.io) == 0 and capsys.readouterr().out == ""  # nothing wanted
    match(tmp_path)
    w.his = ["1"]
    assert R.main(w.io) == 0 and "his CS2 is running" in capsys.readouterr().out
    w.his = []
    practice.ACTIVE.write_text("{}")
    assert R.main(w.io) == 0 and "drill session" in capsys.readouterr().out
    practice.ACTIVE.unlink()
    cliplock.LOCK.write_text(str(os.getpid()))
    assert R.main(w.io) == 0 and "another recorder" in capsys.readouterr().out
    cliplock.LOCK.unlink()
    monkeypatch.setattr(R, "cs2_dir", lambda: None)
    assert R.main(w.io) == 0 and not cliplock.recording()
    monkeypatch.setattr(R, "cs2_dir", lambda: w.cs2)
    taken = []
    real = R.run_match

    def run_match(io, m, cs2):
        taken.append(cliplock.recording())  # the lock is held while it records
        return real(io, m, cs2)

    monkeypatch.setattr(R, "run_match", run_match)
    assert R.main(w.io) == 0 and taken == [True] and "2 of 2 clips" in capsys.readouterr().out
    assert not cliplock.recording() and R._fails()["m1"] == 0
    assert R.main() == 0  # the real Io: everything is recorded already


def test_main_failure_cap_and_yield(w: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    match(tmp_path, "a")
    match(tmp_path, "b")
    calls = []

    def run_match(io, m, cs2):
        calls.append(m["id"])
        raise {"a": OSError("no gamescope"), "b": R.Yield("his CS2 started")}[m["id"]]

    monkeypatch.setattr(R, "run_match", run_match)
    os.utime(tmp_path / "matches" / "a.json", (1, 1))  # b is newer: first
    assert R.main(w.io) == 0
    assert calls == ["b"] and "left for later" in capsys.readouterr().out and R._fails() == {}
    os.utime(tmp_path / "matches" / "b.json", (1, 1))
    os.utime(tmp_path / "matches" / "a.json", (9, 9))
    calls.clear()
    assert R.main(w.io) == 0 and calls == ["a", "b"]  # a failed (counted), b yields
    assert R._fails() == {"a": 1} and "OSError: no gamescope" in capsys.readouterr().out
    monkeypatch.setattr(R, "run_match", lambda io, m, cs2: 0)
    R.main(w.io)
    assert R._fails()["a"] == 2


def test_main_stops_when_he_starts_cs2_between_matches(w: World, tmp_path: Path, monkeypatch, capsys) -> None:
    match(tmp_path, "a")
    match(tmp_path, "b")

    def run_match(io, m, cs2):
        w.his = ["3"]
        return 1

    monkeypatch.setattr(R, "run_match", run_match)
    assert R.main(w.io) == 0
    assert "stopped, his CS2 is running" in capsys.readouterr().out
