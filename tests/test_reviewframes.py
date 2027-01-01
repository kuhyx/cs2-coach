"""coach.reviewframes: the review's frames at his duels, not spread every 37.5 s (review
1797522104), and coach.session_math.death_times, their deaths (no real ffmpeg)."""
from __future__ import annotations

import gzip
import os
import subprocess
import time
from pathlib import Path
from unittest import mock

import pytest

from coach import inputs
from coach import reviewframes as R
from coach.session_math import death_times

STAMP = time.mktime(time.strptime("2026-12-17_164149", "%Y-%m-%d_%H%M%S"))
START = STAMP + 0.6  # the recorder's first frame


def done(out: str = "") -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess([], 0, out, "")


@pytest.fixture
def mkv(tmp_path: Path) -> Path:
    f = tmp_path / "2026-12-17_164149_dm.mkv"
    f.touch()
    os.utime(f, (START + 450, START + 450))  # its last write: the end of its 450 s
    return f


def test_duration_from_ffprobe(mkv: Path) -> None:
    with mock.patch.object(R.subprocess, "run", return_value=done("450.1\n")):
        assert R.duration(mkv) == 450.1
    with mock.patch.object(R.subprocess, "run", return_value=done("N/A")):
        assert R.duration(mkv) is None
    with mock.patch.object(R.subprocess, "run", side_effect=OSError):
        assert R.duration(mkv) is None


def test_video_start_from_its_end_less_its_length(mkv: Path) -> None:
    assert R.video_start(mkv, 450) == pytest.approx(START)
    assert R.video_start(mkv, 30) == STAMP  # its file written long after: the stamp
    assert R.video_start(mkv.with_name("2026-12-17_170000_x.mkv"), 450) == STAMP + 1091  # gone: the stamp
    assert R.video_start(mkv.with_name("clip.mkv"), 450) is None


def test_events_are_moving_and_counter_first_shots_and_deaths() -> None:
    ev = R.events([(10.0, "moving"), (11.0, "still"), (12.0, "counter"), (13.0, "release")], [20.0, "x", True])
    assert [(e["u"], e["lead"], e["tier"]) for e in ev] == [(10.0, 0.2, 0), (12.0, 0.0, 1), (20.0, 0.3, 1)]
    assert ev[0]["at"] == "0.2 s before a first shot fired while moving" and ev[2]["at"] == "his death"


def test_pick_moving_first_then_counter_and_deaths_then_spread() -> None:
    ev = R.events([(100.2, "moving"), (100.5, "moving"), (5000.0, "moving"), (200.0, "counter")], [100.6, 300.3])
    got = R.pick(ev, 0.0, 600.0, n=5)
    assert [(m["t"], m["at"] is None) for m in got] == [(60.0, True), (100.0, False), (180.0, True), (200.0, False),
                                                        (300.0, False)]  # 5000 s is past the video
    assert got[1] == {"t": 100.0, "at": R.SHOTS["moving"][1], "u": 100.2}  # the shot's time; 100.5 and 100.6 share it
    many = R.events([(float(t), "moving") for t in range(10, 130, 10)], [55.0])  # 12 moving shots, 3 frames
    assert [m["t"] for m in R.pick(many, 0.0, 600.0, n=3)] == [39.8, 54.7, 99.8]  # the death keeps a place
    assert R.pick([], 10.0, 600.0, n=2) == [{"t": 150.0, "at": None, "u": 160.0}, {"t": 450.0, "at": None, "u": 460.0}]


def stills(moving: int, counter: int, death: int, n: int = 12) -> tuple[int, int, int]:
    """How many of each pick() takes of that many moments, one every 10 s."""
    firsts = [(10.0 * i, "moving") for i in range(1, moving + 1)]
    firsts += [(3000.0 + 10 * i, "counter") for i in range(counter)]
    got = R.pick(R.events(firsts, [6000.0 + 10 * i for i in range(death)]), 0.0, 9000.0, n=n, spread=False)
    assert [m["t"] for m in got] == sorted(m["t"] for m in got) and len({m["t"] for m in got}) == len(got) <= n
    return tuple(sum(m["at"] == at for m in got) for at in (R.SHOTS["moving"][1], R.SHOTS["counter"][1], "his death"))


def test_pick_keeps_places_for_good_stops_and_deaths() -> None:
    assert stills(49, 27, 74) == (7, 3, 2)  # session 1798639876: all 12 were moving shots
    assert stills(3, 27, 74) == (3, 5, 4)  # too few moving: the others share its places, 3 to 2
    assert stills(49, 1, 74) == (7, 1, 4)
    assert stills(49, 27, 0) == (7, 5, 0)
    assert stills(49, 1, 1) == (10, 1, 1)  # too few of tier 1: back to the moving shots
    assert stills(49, 27, 74, n=6) == (4, 1, 1)
    assert stills(20, 0, 0) == (12, 0, 0)  # one tier only: as before
    assert stills(0, 27, 9) == (0, 9, 3)


def test_pick_shared_frames_give_their_places_back() -> None:
    """A death within GAP_S of a taken moving still has no still of its own."""
    ev = R.events([(10.0 * i, "moving") for i in range(1, 21)], [10.2])
    got = R.pick(ev, 0.0, 600.0, spread=False)
    assert len(got) == 12 and all(m["at"] == R.SHOTS["moving"][1] for m in got)


def log(path: Path, lines: list[str]) -> Path:
    with gzip.open(path, "wt") as f:
        f.write(f"# anchor unix={START:.3f} xtime=0\n" + "".join(ln + "\n" for ln in lines))
    return path


def test_held_keys_at_each_moment(tmp_path: Path) -> None:
    p = log(tmp_path / "a.csv.gz", ["1000,k+,a,,", "1100,k+,w,,", "2000,k-,w,,", "2500,b+,1,,", "3000,k-,a,,",
                                     "3100,k+,d,,"])
    at = [START + 2.5, START + 0.5, START + 1.5, START + 9]
    assert R.held([p], at) == ["a", "", "aw", "d"]
    assert R.held([p], []) == []


def test_held_keys_pressed_in_the_shots_millisecond(tmp_path: Path) -> None:
    """Session 1797584299: a moving shot's frame read keys "" at its time rounded to 10 ms."""
    p = log(tmp_path / "a.csv.gz", ["57104,k+,a,,", "57104,b+,1,,", "57104,k-,a,,", "58000,k+,d,,", "58000,k-,d,,"])
    shots: list = []
    inputs.analyze_log(p, [(START, START + 60)], shots, skip=[])
    assert shots == [(START + 57.104, "moving")]
    u = shots[0][0]
    assert R.held([p], [u, START + 58.0]) == ["a", ""]  # at the click: a; a key event not a click: applied
    with mock.patch.object(R, "grab", return_value=True):
        f = R.frames(Path("2026-12-17_164149_dm.mkv"), tmp_path / "f", 450.0, shots, logs=[p], n=1)
    assert f[0]["keys"] == "a" and f[0]["shot"]["class"] == "moving" and f[0]["u"] == round(u, 2)


def test_grab_one_frame(tmp_path: Path) -> None:
    def run(cmd, **_):
        Path(cmd[-1]).touch()
        return done()
    with mock.patch.object(R.subprocess, "run", side_effect=run) as r:
        assert R.grab(tmp_path / "v.mkv", 1.5, tmp_path / "f.jpg")
    assert r.call_args[0][0][r.call_args[0][0].index("-ss") + 1] == "1.5"
    with mock.patch.object(R.subprocess, "run", return_value=done()):
        assert not R.grab(tmp_path / "v.mkv", 1.5, tmp_path / "g.jpg")  # ffmpeg made no file
    with mock.patch.object(R.subprocess, "run", side_effect=subprocess.TimeoutExpired("ffmpeg", 1)):
        assert not R.grab(tmp_path / "v.mkv", 1.5, tmp_path / "f.jpg")


def test_frames_at_his_duels(mkv: Path, tmp_path: Path) -> None:
    p = log(tmp_path / "a.csv.gz", ["56000,k+,a,,", "57100,b+,1,,", "58000,k-,a,,"])
    seeks: list[float] = []

    def grab(m: Path, t: float, f: Path) -> bool:
        seeks.append(t)
        return t != 90.0
    with mock.patch.object(R, "grab", side_effect=grab):
        shots = R.frames(mkv, tmp_path / "f", 450.0, [(START + 57.1, "moving"), (START + 90.0, "counter")],
                         [START + 80.3], [p], n=4)
        assert R.frames(mkv, tmp_path / "f", None) == []
        spread = R.frames(mkv.with_name("clip.mkv"), tmp_path / "g", 400.0, [(START + 57.1, "moving")], n=2)
    assert seeks[:4] == [56.9, 80.0, 90.0, 168.8]  # the moving shot 0.2 s ahead, the death, the counter shot, one spread
    assert shots[0] == {"file": str(tmp_path / "f" / "f01.jpg"), "t": 56.9, "at": R.SHOTS["moving"][1],
                        "u": round(START + 57.1, 2), "keys": "a",  # the strafe key held at the shot
                        "shot": {"t": 57.1, "class": "moving", "stop_to_shot_ms": None, "gun": None, "kill": None,
                                 "death": False}}
    assert [s["t"] for s in shots] == [56.9, 80.0, 168.8] and shots[1]["keys"] == ""
    assert [s["shot"] for s in shots[1:]] == ["no shot", "no shot"]  # the death, the spread frame
    assert spread[0]["shot"] is None  # no input log, no video start: unknown
    assert [(s["t"], s["at"], s["u"], s["keys"]) for s in spread] == [(100.0, None, None, None),
                                                                     (300.0, None, None, None)]  # no stamp


def test_death_times_from_gsi() -> None:
    a = {"drill": "dm", "mode": "deathmatch"}

    def s(t: float, deaths: object, me: bool = True, mode: str = "deathmatch") -> dict:
        return {"t": t, "mode": mode, "me": me, "deaths": deaths}
    samples = [s(1, 0, me=False), s(2, 0), s(3, 0), s(4, 1),            # died: the post right after his last alive one
               s(10, 1), s(11, None, me=False), s(12, None, me=False), s(14, 2),  # watched his killer: when the view left
               s(20, 2), s(21, 3, mode="menu"), s(30, 0), s(31, 1)]     # off the map, then a new game
    assert death_times(a, samples) == [4, 11, 31]


def test_a_dms_stills_carry_the_speed_at_their_shot() -> None:
    speeds = [(99.0, 200, 76), (100.0, 112, 76)]
    got = R.shot(100.1, 90.0, [(99.0, "still"), (100.0, "moving")], {}, None, None, None, speeds=speeds)
    assert (got["speed"], got["limit"]) == (112, 76)
    assert "speed" not in R.shot(100.1, 90.0, [(100.0, "moving")], {}, None, None, None)
