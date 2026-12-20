"""coach.framewhite and the landing frame's timing in coach.nadeframes (review 1797758181: the
landing views at t=11.9 and t=96.8 were pure white, a self-flash hid where the flash landed;
no real ffmpeg)."""
from __future__ import annotations

import subprocess
from pathlib import Path
from unittest import mock

from test_nadeframes import row
from test_reviewframes import START, mkv  # noqa: F401  (the fixture)

from coach import framewhite as W
from coach import nadeframes as N
from coach import reviewframes as R


def ran(px: bytes) -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess([], 0, px, b"")


def test_white_is_a_mean_brightness_over_90_percent(tmp_path: Path) -> None:
    f = tmp_path / "f.jpg"
    assert not W.white(f)   # no frame
    f.write_bytes(b"jpg")
    cases = {bytes([255] * 96 + [20] * 4): True, bytes([240] * 80 + [20] * 20): False, bytes([255] * 80 + [180] * 20): True,
             bytes([229] * 100): False, b"": False}   # 0.96 with 80 % of it at 235 (f07, 1797759620) is white
    for px, want in cases.items():
        with mock.patch.object(W.subprocess, "run", return_value=ran(px)) as run:
            assert W.white(f) is want
    assert run.call_args.args[0][:4] == ["ffmpeg", "-loglevel", "error", "-i"]
    for err in (OSError("no ffmpeg"), subprocess.TimeoutExpired("ffmpeg", 60)):
        with mock.patch.object(W.subprocess, "run", side_effect=err):
            assert not W.white(f)


def grabber(tmp_path: Path, seeks: list[float], fail: tuple = ()):  # noqa: ANN201
    def grab(m: Path, t: float, f: Path) -> bool:
        seeks.append(t)
        if t in fail:
            return False
        f.write_text(str(t))
        return True
    return grab


def test_a_white_frame_is_retaken_half_a_second_later_until_clear(tmp_path: Path) -> None:
    f, seeks = tmp_path / "f02.jpg", []
    f.write_text("11.9")
    m = {"t": 11.9, "at": "the landing view 0.5 s after the burst, spot 1", "u": 5.0, "clear_s": 2.5, "lead": -0.5}
    with mock.patch.object(W, "white", side_effect=lambda p: p.read_text() in ("11.9", "12.4")):
        got = W.clear(Path("v.mkv"), m, f, grabber(tmp_path, seeks))
    assert seeks == [12.4, 12.9] and f.read_text() == "12.9" and not (tmp_path / "f02_next.jpg").exists()
    assert got == m | {"t": 12.9, "at": "the landing view 0.5 s after the burst, spot 1 (retaken 1.0 s later: white)"}
    assert W.clear(Path("v.mkv"), {"t": 1.0, "at": "x"}, f, grabber(tmp_path, seeks)) == {"t": 1.0, "at": "x"}


def test_still_white_at_its_last_moment_or_a_failed_retake_says_so(tmp_path: Path) -> None:
    f, seeks = tmp_path / "f.jpg", []
    with mock.patch.object(W, "white", return_value=True):
        got = W.clear(Path("v.mkv"), {"t": 10.0, "at": "a", "clear_s": 1.2, "lead": -0.5}, f, grabber(tmp_path, seeks, fail=(13.5, 9.3)))
        assert seeks == [10.5, 11.0, 13.5, 9.3] and got["t"] == 11.0 and got["at"] == "a (retaken 1.0 s later: white), still white"
        got = W.clear(Path("v.mkv"), {"t": 10.0, "at": "a", "clear_s": 2.0, "lead": -0.5}, f, grabber(tmp_path, seeks, fail=(10.5, 13.5, 9.3)))
        assert got["t"] == 10.0 and got["at"] == "a, still white"   # the retake failed: the first one stays


def test_the_landing_frame_waits_out_his_self_blind() -> None:
    def burst(**k: object) -> tuple[float, float]:
        e = N.events([row(1, 100.0, first=True, **k)])[1]
        return -e["lead"], e["clear_s"]
    assert burst() == (0.5, 2.5) and burst(self_blind_s=0.0) == (0.5, 2.5)   # none read, or none: as before
    assert burst(self_blind_s=2.1) == (2.3, 0.7)    # burst + self_blind_s + 0.2 s
    assert burst(self_blind_s=4.5) == (3.0, 0.0)    # at most 3 s
    assert burst(self_blind_s=2.5, result="landed", view="hints") == (2.3, 0.0)   # a land's view ends at 2.5 s
    assert N.events([row(1, 100.0, first=True, self_blind_s=2.1)])[1]["at"].startswith("the landing view 2.3 s after")


def test_frames_retake_a_white_landing_view(mkv: Path, tmp_path: Path) -> None:  # noqa: F811
    seeks: list[float] = []
    evs = N.events([row(2, START + 101.5, first=True)])
    with mock.patch.object(R, "grab", side_effect=grabber(tmp_path, seeks)), \
            mock.patch.object(W, "white", side_effect=lambda p: p.read_text() == "102.0"):
        shots = R.frames(mkv, tmp_path / "f", 450.0, evs=evs, n=2, spread=False)
    assert seeks == [99.9, 102.0, 102.5]   # the release, the burst, the burst again 0.5 s later
    assert [s["t"] for s in shots] == [99.9, 102.5] and shots[1]["at"].endswith("(retaken 0.5 s later: white)")
    assert shots[1]["u"] == round(START + 101.5, 2)


def test_a_view_white_to_its_end_is_taken_4_s_after_the_burst_or_just_before_the_pop(tmp_path: Path) -> None:
    f, seeks = tmp_path / "f.jpg", []
    f.write_text("10.0")
    m = {"t": 10.0, "at": "the landing view 0.5 s after the burst, spot 4 (Ramp), try 1", "clear_s": 0.5, "lead": -0.5}
    with mock.patch.object(W, "white", side_effect=lambda p: p.read_text() in ("10.0", "10.5")):
        got = W.clear(Path("v.mkv"), m, f, grabber(tmp_path, seeks))
    assert seeks == [10.5, 13.5] and f.read_text() == "13.5" and not (tmp_path / "f_next.jpg").exists()
    assert got == m | {"t": 13.5, "at": "the view 4 s after the burst (the landing view stayed white), spot 4 (Ramp), try 1"}
    seeks.clear()   # that one white too: the burst 0.2 s before
    f.write_text("10.0")
    with mock.patch.object(W, "white", return_value=True):
        got = W.clear(Path("v.mkv"), m, f, grabber(tmp_path, seeks))
    assert seeks == [10.5, 13.5, 9.3] and f.read_text() == "9.3" and got["t"] == 9.3
    assert got["at"] == ("just before the pop, 0.2 s before the burst (the landing view stayed white), spot 4 (Ramp), try 1")
    seeks.clear()   # the 4 s grab fails (video ends), the pop one works
    f.write_text("10.0")
    with mock.patch.object(W, "white", return_value=True):
        got = W.clear(Path("v.mkv"), m, f, grabber(tmp_path, seeks, fail=(13.5,)))
    assert seeks == [10.5, 13.5, 9.3] and got["t"] == 9.3
    seeks.clear()   # neither can be taken: the last retake stays, still white
    f.write_text("10.0")
    with mock.patch.object(W, "white", return_value=True):
        got = W.clear(Path("v.mkv"), m | {"t": 0.3}, f, grabber(tmp_path, seeks, fail=(3.8,)))
    assert seeks == [0.8, 3.8] and got["t"] == 0.8 and got["at"].endswith("(retaken 0.5 s later: white), still white")
    assert not (tmp_path / "f_next.jpg").exists()
