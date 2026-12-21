"""coach.roundclips.run_batch and main with everything faked (the fake machine is in test_roundclips)."""
from __future__ import annotations

import os
import signal
from pathlib import Path

import pytest

from coach import clipcut, cliplock, practice, roundclips as R
from tests.test_roundclips import World, match, w  # noqa: F401 - w is the fixture


def two(tmp: Path) -> None:
    match(tmp, "a")
    match(tmp, "b", [{"tick": 2000}])
    os.utime(tmp / "matches" / "b.json", (1, 1))  # a is newer: first


def test_batch_records_every_match_on_one_launch_and_cleans_up(w: World, tmp_path: Path) -> None:
    two(tmp_path)
    base = tmp_path / "steam" / "userdata" / "49383814" / "730" / "remote"
    base.mkdir(parents=True)
    (base / "keys.vcfg").write_text("mine")
    cfg = w.cs2 / "game" / "csgo" / "cfg"
    (cfg / "autoexec.cfg").write_text("his")
    seen, orig = {}, w.popen

    def popen(cmd, **kw):  # the cfgs exist while the game runs; CS2 rewrites his keys on its way
        p = orig(cmd, **kw)
        if "gamescope" in cmd:
            seen["clipcfg"] = (cfg / "cs2coachclip.cfg").read_text()
            seen["bind"] = (cfg / "cs2coachbind.cfg").read_text()
            seen["spec"] = (cfg / "cs2coachspec.cfg").read_text()
            (base / "keys.vcfg").write_text("clip binds")
        return p

    w.io.popen = popen
    assert R.run_batch(w.io, R.wanted(), w.cs2) == (3, 0)
    assert seen["clipcfg"] == f"playdemo {tmp_path}/demos/a.dem\nexec cs2coachbind\n"
    assert 'bind F9 "exec cs2coachgo"' in seen["bind"] and "spec_mode 2" in seen["spec"]
    assert os.listdir(cfg) == ["autoexec.cfg"] and (base / "keys.vcfg").read_text() == "mine"
    assert [(R.CLIPS / m / f"{t}.mkv").read_bytes() for m, t in (("a", 1000), ("a", 5000), ("b", 2000))] == [b"clip"] * 3
    assert not list(R.CLIPS.glob("*/*.part")) and not R.WORK.joinpath("session.mkv").exists()
    # one launch: F9 goto, F11 (first clip of a match), F10 first person; F6 plays the next demo
    assert w.keys == ["F9", "F11", "F10", "F9", "F10", "F6", "F9", "F11", "F10"]
    assert {c[1] for c in w.calls if c[0][0] == "xdotool"} == {":7"}
    assert len([c for c, p in w.procs if "gamescope" in c]) == 1 and ("pg", 4242, signal.SIGKILL) in w.killed
    gs = next(c for c, p in w.procs if "gamescope" in c)
    assert gs[:3] == ["nice", "-n", "19"] and gs[-2:] == ["+exec", "cs2coachclip"] and "headless" in gs
    gst, ff = [(c, p) for c, p in w.procs if "gst-launch-1.0" in c][0], [c for c, p in w.procs if "ffmpeg" in c]
    assert gst[1].sent == [signal.SIGINT] and "path=90" in gst[0] and len(ff) == 1
    assert f"framerate={clipcut.rate(clipcut.SPEED)}/1" in " ".join(gst[0]) and f"{clipcut.rate(clipcut.SPEED)}" in ff[0]
    assert len(w.cuts) == 3 and all(c[:3] == ["nice", "-n", "19"] for c in w.cuts)
    assert (["renice", "-n", "19", "-p", "77"], None) in w.calls
    assert R._fails() == {"a": 0, "b": 0}


def test_failed_cut_leaves_no_clip_and_counts(w: World, tmp_path: Path) -> None:
    match(tmp_path)
    w.ffmpeg_ok = False
    assert R.run_batch(w.io, R.wanted(), w.cs2) == (0, 0)
    assert not list((R.CLIPS / "m1").glob("*")) and R._fails() == {"m1": 1}


def test_a_jumpy_clip_is_deleted_and_is_no_failure_above_speed_1(w: World, tmp_path: Path, capsys) -> None:
    match(tmp_path)
    w.smooth_to = 2
    assert R.run_batch(w.io, R.wanted(), w.cs2, 4) == (0, 2)
    assert not list((R.CLIPS / "m1").glob("*")) and R._fails() == {"m1": 0}
    assert "m1: 0 of 2 clips at 4x, 2 too jumpy" in capsys.readouterr().out
    assert R.run_batch(w.io, R.wanted(), w.cs2, 2) == (2, 0) and R._fails() == {"m1": 0}
    assert "m1: 2 of 2 clips at 2x\n" in capsys.readouterr().out and w.speed == 2


def test_a_jumpy_clip_at_speed_1_counts_as_a_failure_but_stays_marked_for_a_later_run(w: World, tmp_path: Path) -> None:
    match(tmp_path)
    w.smooth_to = 0
    assert R.run_batch(w.io, R.wanted(), w.cs2, 1) == (0, 2)
    assert sorted(f.name for f in (R.CLIPS / "m1").iterdir()) == ["1000.mkv", "1000.rough", "5000.mkv", "5000.rough"]
    assert R._fails() == {"m1": 1} and [t for t, _ in R.wanted()[0]["clips"]] == [1000, 5000]  # to be recorded again
    w.smooth_to = 99
    assert R.run_batch(w.io, R.wanted(), w.cs2, 1) == (2, 0)  # a smooth take replaces them
    assert sorted(f.name for f in (R.CLIPS / "m1").iterdir()) == ["1000.mkv", "5000.mkv"] and not R.wanted()


@pytest.mark.parametrize("display", [":0", ""])
def test_never_types_into_his_desktop(w: World, tmp_path: Path, display: str) -> None:
    match(tmp_path)
    w.display = display
    assert R.run_batch(w.io, R.wanted(), w.cs2) == (0, 0)  # no nested display ever: no clips, one failure
    assert w.keys == [] and R._fails() == {"m1": 1}


def test_dead_gamescope_is_a_failure_and_leaves_nothing(w: World, tmp_path: Path, capsys) -> None:
    match(tmp_path)
    w.gs_rc = 1
    assert R.run_batch(w.io, R.wanted(), w.cs2) == (0, 0)
    assert "gamescope exited" in capsys.readouterr().out and R._fails() == {"m1": 1}
    assert not (w.cs2 / "game" / "csgo" / "cfg" / "cs2coachclip.cfg").exists()


def test_his_cs2_ends_the_run_at_once_and_nothing_is_cut(w: World, tmp_path: Path) -> None:
    two(tmp_path)
    orig = w.sleep

    def sleep(s):
        orig(s)
        if w.keys.count("F9") == 2:
            w.his = ["999"]

    w.io.sleep = sleep
    with pytest.raises(R.Yield):
        R.run_batch(w.io, R.wanted(), w.cs2)
    assert not R.CLIPS.exists() and w.killed and not w.cuts and R._fails() == {}


def test_a_failing_match_stops_the_batch_but_the_clips_before_it_are_cut(w: World, tmp_path: Path,
                                                                         monkeypatch, capsys) -> None:
    two(tmp_path)

    def switch(self, m):
        raise OSError("no cfg")

    monkeypatch.setattr(R.Job, "switch", switch)
    assert R.run_batch(w.io, R.wanted(), w.cs2) == (2, 0)
    assert "b: no clips, OSError: no cfg" in capsys.readouterr().out
    assert R._fails() == {"b": 1, "a": 0} and not (R.CLIPS / "b").exists()


def test_batch_stops_when_he_starts_cs2_between_matches(w: World, tmp_path: Path, monkeypatch, capsys) -> None:
    two(tmp_path)
    record = R.Job.record

    def rec(self, m, marks):
        record(self, m, marks)
        w.his = ["3"]

    monkeypatch.setattr(R.Job, "record", rec)
    assert R.run_batch(w.io, R.wanted(), w.cs2) == (2, 0)  # a is cut, b is left for later (no failure)
    assert "stopped, his CS2 is running" in capsys.readouterr().out and R._fails() == {"a": 0}
    assert "F6" not in w.keys


def test_main_paths(w: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    sigs = []
    monkeypatch.setattr(R.signal, "signal", lambda *a: sigs.append(a))
    assert R.main(w.io) == 0 and capsys.readouterr().out == ""  # nothing wanted
    assert sigs == [(signal.SIGTERM, R._term)]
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
    taken, real = [], R.run_batch

    def run_batch(io, todo, cs2, speed):
        taken.append(cliplock.recording())  # the lock is held while it records
        return real(io, todo, cs2, speed)

    monkeypatch.setattr(R, "run_batch", run_batch)
    assert R.main(w.io) == 0 and taken == [True] and "2 of 2 clips" in capsys.readouterr().out
    assert not cliplock.recording() and R._fails()["m1"] == 0
    assert R.main() == 0  # the real Io: everything is recorded already


def test_main_records_the_jumpy_clips_again_one_speed_slower(w: World, tmp_path: Path, monkeypatch, capsys) -> None:
    match(tmp_path)
    monkeypatch.setattr(R.signal, "signal", lambda *a: None)
    monkeypatch.setattr(clipcut, "LADDER", (8, 4, 2, 1))
    w.smooth_to = 2
    assert R.main(w.io) == 0
    out = capsys.readouterr().out
    assert [c[c.index("-vf") + 1] for c in w.cuts] == ["setpts=8*PTS"] * 2 + ["setpts=4*PTS"] * 2 + ["setpts=2*PTS"] * 2
    assert "0 of 2 clips at 8x, 2 too jumpy" in out and "2 of 2 clips at 2x\n" in out
    assert len(list((R.CLIPS / "m1").glob("*.mkv"))) == 2 and R._fails() == {"m1": 0}


def test_main_gives_up_on_clips_jumpy_even_at_speed_1(w: World, tmp_path: Path, monkeypatch) -> None:
    match(tmp_path)
    monkeypatch.setattr(R.signal, "signal", lambda *a: None)
    monkeypatch.setattr(clipcut, "LADDER", (2, 1))
    w.smooth_to = 0
    assert R.main(w.io) == 0
    assert len(w.cuts) == 4 and R._fails() == {"m1": 1}
    assert sorted(f.name for f in (R.CLIPS / "m1").glob("*.mkv")) == ["1000.mkv", "5000.mkv"]  # the rough takes stay


def test_main_stops_when_nothing_is_wanted_any_more_after_a_pass(w: World, tmp_path: Path, monkeypatch) -> None:
    match(tmp_path)
    monkeypatch.setattr(R.signal, "signal", lambda *a: None)
    passes, real = [], R.wanted
    monkeypatch.setattr(R, "run_batch", lambda io, todo, cs2, speed: passes.append(speed) or (0, 1))
    monkeypatch.setattr(R, "wanted", lambda: real() if not passes else [])
    assert R.main(w.io) == 0 and passes == [clipcut.LADDER[0]]


def test_main_waits_for_a_quiet_machine_before_each_pass(w: World, tmp_path: Path, monkeypatch) -> None:
    match(tmp_path)
    monkeypatch.setattr(R.signal, "signal", lambda *a: None)
    monkeypatch.setattr(clipcut, "LADDER", (2, 1))
    w.smooth_to = 1
    waits = []
    monkeypatch.setattr(R.clipwait, "calm", lambda io: waits.append(w.speed))
    assert R.main(w.io) == 0 and waits == [0, 2]  # before the 2x pass (nothing cut yet), before the 1x one


def test_main_failure_and_yield(w: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    two(tmp_path)
    monkeypatch.setattr(R.signal, "signal", lambda *a: None)
    seen = []

    def run_batch(io, todo, cs2, speed):
        seen.append([m["id"] for m in todo])
        raise R.Yield("his CS2 started")

    monkeypatch.setattr(R, "run_batch", run_batch)
    assert R.main(w.io) == 0
    assert seen == [["a", "b"]] and "left for later" in capsys.readouterr().out and R._fails() == {}
    assert not cliplock.recording()

    def boom(io, todo, cs2, speed):
        raise OSError("no gamescope")

    monkeypatch.setattr(R, "run_batch", boom)
    assert R.main(w.io) == 0
    assert R._fails() == {"a": 1} and "OSError: no gamescope" in capsys.readouterr().out
    assert not cliplock.recording()


def test_term_unwinds_with_143() -> None:
    with pytest.raises(SystemExit) as e:
        R._term(signal.SIGTERM, None)
    assert e.value.code == 143


def test_the_batch_publishes_every_stage_and_ends_with_all_steps_done(w: World, tmp_path: Path, monkeypatch) -> None:
    """kuhy, 2026-12-21: "no progress bar ... is it encoding the video now? make it as atomic as possible"."""
    two(tmp_path)
    seen = []
    put = R.clipstatus.Tracker.put
    monkeypatch.setattr(R.clipstatus.Tracker, "put", lambda t, state: (seen.append((t.label, t.finished, t.total)), put(t, state))[1])
    assert R.run_batch(w.io, R.wanted(), w.cs2) == (3, 0)
    labels = [s[0] for s in seen]
    for part in ("Starting the hidden CS2", "loading the demo", "connecting the video capture", "Match 1 of 2: Recording clip 1 of 2, playing it",
                 "Match 2 of 2: Loading its demo", "Match 2 of 2: Recorded clip 1 of 1", "Stopping the capture",
                 "(encoding)", "are smooth", "3 of 3 clips recorded"):
        assert any(part in label for label in labels), part
    assert {s[2] for s in seen} == {1 + 1 + 3 + 1} and [s[1] for s in seen] == sorted(s[1] for s in seen)  # steps only go up
    last = R.clipstatus._read("progress.json")
    assert (last["state"], last["done"], last["total"]) == ("done", 6, 6)


def test_a_click_that_finds_nothing_to_do_closes_its_queued_bar_and_its_priority(w: World, tmp_path: Path) -> None:
    """A second "Record now" after the first finished left now.json and a queued bar behind."""
    from coach import clipstatus as S
    match(tmp_path)
    S._write("now.json", {"id": "m1"})
    S.queue("m1")
    assert S.progress("m1")
    (tmp_path / "demos" / "m1.dem").unlink()  # nothing wanted any more
    assert R.main(w.io) == 0
    assert S.progress("m1") is None and S.priority() is None
    assert S._read("progress.json")["label"] == "Nothing to record"
