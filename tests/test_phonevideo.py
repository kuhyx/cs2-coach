"""coach.phonevideo: the phone-sized copies of the session videos and round clips, none over 10 MB."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from unittest import mock

import pytest

from coach import phonevideo as pv


@pytest.fixture(autouse=True)
def _dirs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pv, "OUT", tmp_path / "phone")
    monkeypatch.setattr(pv, "LOCK", tmp_path / "phone" / ".lock")
    monkeypatch.setattr(pv.roundclips, "CLIPS", tmp_path / "clips")
    monkeypatch.setattr(pv.sessionreview, "REVIEWS", tmp_path / "reviews")
    (tmp_path / "reviews").mkdir()


def fake_run(sizes: list[int], seconds: str = "100.0"):
    """A run(): ffprobe answers [seconds], each ffmpeg writes the next of [sizes] bytes to its output."""
    calls: list[list[str]] = []

    def run(cmd, **_kw):
        calls.append(cmd)
        if cmd[0] == "ffprobe":
            return subprocess.CompletedProcess(cmd, 0, seconds, "")
        Path(cmd[-1]).write_bytes(b"x" * sizes.pop(0))
        return subprocess.CompletedProcess(cmd, 0, b"", b"")

    run.calls = calls  # type: ignore[attr-defined]
    return run


def test_paths_and_ready(tmp_path: Path) -> None:
    assert pv.video_out("7") == tmp_path / "phone" / "videos" / "7.mp4"
    assert pv.clip_out("m", "9") == tmp_path / "phone" / "clips" / "m_9.mp4"
    src, out = tmp_path / "a.mkv", tmp_path / "a.mp4"
    assert not pv.ready(src, out)
    src.write_bytes(b"s")
    out.write_bytes(b"o")
    os.utime(src, (100, 100))
    os.utime(out, (200, 200))
    assert pv.ready(src, out)
    os.utime(src, (300, 300))  # re-recorded: the copy is stale
    assert not pv.ready(src, out)


def test_plan_steps_down_with_the_length() -> None:
    clip = pv.plan(8)
    assert (clip["height"], clip["fps"], clip["audio_bps"]) == (720, 30, 32_000)
    assert clip["video_bps"] > 5_000_000  # a short video gets the budget, not a thin trickle
    assert clip["video_bps"] + clip["audio_bps"] <= pv.MAX_BPS
    assert pv.plan(40)["height"] == 540
    two_min = pv.plan(120)
    assert (two_min["height"], two_min["audio_bps"]) == (432, 32_000)
    five_min = pv.plan(300)  # too little left for sound
    assert (five_min["height"], five_min["audio_bps"]) == (360, 0)
    hour = pv.plan(3578)
    assert (hour["height"], hour["fps"], hour["audio_bps"]) == (180, 8, 0)
    assert pv.plan(3578, 0.5)["video_bps"] < hour["video_bps"]
    assert pv.plan(10 ** 9)["video_bps"] == 1000  # never zero
    for seconds in (8, 60, 300, 900, 3578, 7200):  # the rate always fits the size, whatever the length
        p = pv.plan(seconds)
        assert (p["video_bps"] + p["audio_bps"]) * seconds / 8 <= pv.AIM + 1000 * seconds / 8


def test_command_has_the_picture_and_sound(tmp_path: Path) -> None:
    c = pv.command(Path("in.mkv"), tmp_path / "o.mp4", pv.plan(8))
    assert c[:5] == ["nice", "-n", "19", "ionice", "-c3"] and "libx265" in c and "scale=-2:'min(720,ih)'" in " ".join(c)
    assert "-an" not in c and c[c.index("-b:a") + 1] == "32000"
    assert "-an" in pv.command(Path("in.mkv"), tmp_path / "o.mp4", pv.plan(3578))


def test_seconds_of() -> None:
    assert pv.seconds_of(Path("x"), fake_run([], "12.5\n")) == 12.5
    assert pv.seconds_of(Path("x"), fake_run([], "N/A")) == 0.0


def test_compress_keeps_the_first_copy_under_the_limit(tmp_path: Path) -> None:
    src, out = tmp_path / "a.mkv", tmp_path / "o" / "a.mp4"
    run = fake_run([1000])
    assert pv.compress(src, out, run) == 1000
    assert out.read_bytes() == b"x" * 1000 and not out.with_name("a.mp4.part").exists()


def test_compress_again_at_a_lower_rate_when_over(tmp_path: Path) -> None:
    src, out = tmp_path / "a.mkv", tmp_path / "a.mp4"
    run = fake_run([pv.LIMIT + 1, 500])
    assert pv.compress(src, out, run) == 500
    rates = [int(c[c.index("-b:v") + 1]) for c in run.calls if c[0] == "nice"]
    assert rates[1] < rates[0]


def test_compress_gives_up_over_the_limit(tmp_path: Path) -> None:
    src, out = tmp_path / "a.mkv", tmp_path / "a.mp4"
    with pytest.raises(pv.TooBig):
        pv.compress(src, out, fake_run([pv.LIMIT + 1] * pv.TRIES))
    assert not out.exists() and not out.with_name("a.mp4.part").exists()


def library(tmp_path: Path) -> tuple[Path, Path]:
    """Two clips (the newer one first) and reviews: one with a video, one with none, one broken, one gone."""
    clips = tmp_path / "clips" / "m1"
    clips.mkdir(parents=True)
    old, new = clips / "100.mkv", clips / "200.mkv"
    old.write_bytes(b"c")
    new.write_bytes(b"c")
    os.utime(old, (1, 1))
    os.utime(new, (2, 2))
    video = tmp_path / "s.mkv"
    video.write_bytes(b"v")
    rev = tmp_path / "reviews"
    (rev / "1.json").write_text(json.dumps({"video": str(video)}))
    (rev / "2.json").write_text(json.dumps({"video": None}))
    (rev / "3.json").write_text("{")
    (rev / "4.json").write_text(json.dumps({"video": str(tmp_path / "gone.mkv")}))
    return video, new


def test_jobs_clips_first_then_videos_newest_first(tmp_path: Path) -> None:
    video, _ = library(tmp_path)
    names = [n for n, _s, _o in pv.jobs()]
    assert names == ["clip m1/200", "clip m1/100", "video 1"]
    assert list(pv.jobs())[2][2] == pv.video_out("1")
    assert list(pv.jobs())[0][1].name == "200.mkv" and video.is_file()


def test_make_missing_skips_done_and_failed_and_marks_failures(tmp_path: Path) -> None:
    video, _ = library(tmp_path)
    done = pv.clip_out("m1", "200")
    done.parent.mkdir(parents=True)
    done.write_bytes(b"d")  # newer than its source: ready
    bad = pv.clip_out("m1", "100")
    bad.with_name(bad.name + ".fail").write_text("old")  # failed already for this source
    run = fake_run([700])
    assert pv.make_missing(run) == {}
    assert pv.video_out("1").read_bytes() == b"x" * 700
    assert [c[c.index("-i") + 1] for c in run.calls if c[0] == "nice"] == [str(video)]

    def boom(cmd, **_kw):
        if cmd[0] == "ffprobe":
            return subprocess.CompletedProcess(cmd, 0, "5", "")
        raise subprocess.CalledProcessError(1, cmd)

    pv.video_out("1").unlink()
    errors = pv.make_missing(boom)
    assert list(errors) == ["video 1"]
    assert pv.failed(video, pv.video_out("1")) and pv.make_missing(boom) == {}  # not tried again
    assert not pv.failed(tmp_path / "nowhere", pv.video_out("9"))


def test_lock_kick_and_serve(tmp_path: Path) -> None:
    src, out = tmp_path / "s.mkv", pv.video_out("1")
    src.write_bytes(b"v")
    with mock.patch.object(pv.subprocess, "Popen") as popen:
        assert pv.kick() is True
        popen.assert_called_once()
        assert popen.call_args.args[0][-2:] == ["-m", "coach.phonevideo"]
        code, body, ctype, _h = pv.serve(src, out)  # not made: preparing, the worker started
        assert (code, json.loads(body), ctype) == (409, {"error": "preparing"}, "application/json")
        assert popen.call_count == 2
        held = pv._lock()
        assert held is not None and pv._lock() is None  # a second worker finds it held
        assert pv.kick() is False and popen.call_count == 2
        os.close(held)
    out.parent.mkdir(parents=True)
    out.write_bytes(b"o")
    assert pv.serve(src, out) == out
    os.utime(src, (10 ** 10, 10 ** 10))  # re-recorded
    out.with_name(out.name + ".fail").write_text("x")
    os.utime(out.with_name(out.name + ".fail"), (10 ** 10 + 1, 10 ** 10 + 1))
    assert pv.serve(src, out)[0] == 404


def test_main(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    with mock.patch.object(pv, "make_missing", return_value={}) as made:
        assert pv.main() == 0 and made.call_count == 1
        held = pv._lock()
        assert pv.main() == 0 and made.call_count == 1  # another worker runs: nothing to do
        os.close(held)  # type: ignore[arg-type]
    with mock.patch.object(pv, "make_missing", return_value={"video 1": "boom"}):
        assert pv.main() == 1
    assert "video 1: boom" in capsys.readouterr().err
