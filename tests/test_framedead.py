"""coach.framedead: a review's death stills before the view after the death, half of them from the
longest run without a kill (review 1798462069; no real ffmpeg)."""
from __future__ import annotations

import subprocess
from pathlib import Path
from unittest import mock

import pytest
from test_reviewframes import START, log, mkv  # noqa: F401  (the fixture)

from coach import framedead as D
from coach import reviewframes as R

N = D.SIZE[0] * D.SIZE[1]
ALIVE, HURT, PINK, BLACK, SAND = (90, 95, 88), (110, 102, 98), (150, 110, 130), (3, 3, 3), (180, 150, 110)


def clip(*parts: tuple[tuple[int, int, int], int]) -> bytes:
    """The raw picture of these (colour, looks)."""
    return b"".join(bytes(c) * N * k for c, k in parts)


def ran(px: bytes) -> mock.Mock:
    return mock.Mock(return_value=subprocess.CompletedProcess([], 0, px, b""))


def test_onset_is_the_last_long_stretch() -> None:
    def at(s: str) -> int | None:
        return D.onset([c == "#" for c in s])
    assert at("......####") == 6 and at("..#####...") == 2
    assert at("..####...###..") == 9   # two deaths: the one the post is about, the last
    assert at("..####...##.#.") == 2   # a flash after it
    assert at(".......##") is at("....") is at("") is None
    assert at("######") is at("####...") is None  # his desktop; a death that started before the clip
    assert at("####..####") == 6


@pytest.mark.parametrize("px, want", [
    (clip((ALIVE, 30), (HURT, 3), (PINK, 12)), 99.3),
    (clip((SAND, 20), (PINK, 5), (BLACK, 10), (ALIVE, 10)), 98.0),  # posted after he was back
    (clip((ALIVE, 40), (PINK, 5)) + b"\x00" * 50, 100.0),           # a cut last picture is no look
    (clip((BLACK, 45)), None), (clip((ALIVE, 45)), None), (b"", None)])
def test_start_of_the_view_after_the_death(px: bytes, want: float | None) -> None:
    with mock.patch.object(D.subprocess, "run", ran(px)) as run:
        assert D.start(Path("v.mkv"), 100.0) == (want if want is None else pytest.approx(want))
    cmd = run.call_args.args[0]
    assert cmd[cmd.index("-ss") + 1] == "96.00" and cmd[cmd.index("-t") + 1] == "4.50"
    assert cmd.index("-ss") < cmd.index("-i")  # a seek, not the whole video


def test_start_near_the_videos_start_and_without_ffmpeg() -> None:
    with mock.patch.object(D.subprocess, "run", ran(clip((ALIVE, 10), (PINK, 10)))) as run:
        assert D.start(Path("v.mkv"), 1.5) == 1.0
    assert run.call_args.args[0][run.call_args.args[0].index("-ss") + 1] == "0.00"
    for err in (OSError("no ffmpeg"), subprocess.TimeoutExpired("ffmpeg", 60)):
        with mock.patch.object(D.subprocess, "run", side_effect=err):
            assert D.start(Path("v.mkv"), 1.5) is None


def test_living_moves_only_a_death() -> None:
    m = {"t": 217.99, "lead": 0.3, "at": "his death", "u": 1000.0, "kind": "death"}
    with mock.patch.object(D, "start", return_value=217.29) as start:
        got = D.living(Path("v.mkv"), m)
        assert D.living(Path("v.mkv"), {"t": 5.0, "at": None, "u": 1.0}) == {"t": 5.0, "at": None, "u": 1.0}
    assert start.call_args.args[1] == pytest.approx(218.29) and start.call_count == 1
    assert got == m | {"t": 216.89, "u": pytest.approx(999.0), "at": "0.4 s before his death"}  # the keys at the death itself
    with mock.patch.object(D, "start", return_value=0.2):
        assert D.living(Path("v.mkv"), m)["t"] == 0.0
    with mock.patch.object(D, "start", return_value=None):
        assert D.living(Path("v.mkv"), m) is m


def runs(deaths: list[float], kills: list[float] | None) -> list[float]:
    return [e["u"] for e in D.run(R.events([(1.0, "moving")], deaths), kills) if e.get("run")]


def test_run_is_the_most_deaths_in_a_row_without_a_kill() -> None:
    assert runs([10, 20, 30, 40, 50, 60], [5, 15, 45]) == [20, 30, 40]
    assert runs([10, 20, 30, 40], [25]) == [10, 20]  # as long: the first
    assert runs([10, 20], []) == [10, 20]            # no kill at all
    assert runs([10, 20], [15]) == runs([], []) == runs([10, 20], None) == []  # None: kills not saved
    at = [e["at"] for e in D.run(R.events([(1.0, "moving")], [10, 20]), [])]
    assert at == [R.SHOTS["moving"][1]] + ["his death (one of 2 in a row without a kill)"] * 2
    ev = [{"u": 5.0, "lead": 0.0, "at": "a release", "tier": 0}]
    assert D.run(ev, [1.0]) == ev  # a drill's own moments


def test_first_gives_the_run_half_and_the_rest_the_other_half() -> None:
    def split(run: int, rest: int, k: int) -> tuple[int, int]:
        got = D.first([{"t": i, "run": True} for i in range(run)] + [{"t": 100 + i} for i in range(rest)], k, R._thin)
        return sum(bool(m.get("run")) for m in got), sum(not m.get("run") for m in got)
    assert [split(7, 60, k) for k in (1, 2, 3, 5, 0)] == [(1, 0), (1, 1), (2, 1), (3, 2), (0, 0)]
    assert split(2, 60, 8) == (2, 6) and split(7, 1, 5) == (4, 1) and split(0, 9, 4) == (0, 4)
    assert split(2, 1, 9) == (2, 1)


def test_frames_take_deaths_alive_and_from_the_run(mkv: Path, tmp_path: Path) -> None:  # noqa: F811
    """10 moving shots, one counter-strafed one and 8 deaths, four of them (200 to 230) in a row without a
    kill; the five while he was out of CS2 are no run of his."""
    p = log(tmp_path / "a.csv.gz", ["228000,k+,a,,", "229500,k-,a,,"])
    firsts = [(START + 10 * i, "moving") for i in range(1, 11)] + [(START + 400, "counter")]
    deaths = [START + t for t in (120, 130, 200, 210, 220, 230, 300, 310, 350, 351.5, 353, 354.5, 356)]
    kills = [START + t for t in (125, 135, 235, 305, 320, 360)]
    with mock.patch.object(R, "grab", return_value=True), \
            mock.patch.object(D, "start", side_effect=lambda m, post: post - 1 if post < 300 else None):
        got = R.frames(mkv, tmp_path / "f", 450.0, firsts, deaths, [p], kills=kills, away=[(START + 349, START + 357)])
    dead = [f for f in got if "his death" in f["at"]]
    assert [f["t"] for f in got] == sorted(f["t"] for f in got) and len(got) == 12
    ran_ = [f for f in dead if "one of 4 in a row without a kill" in f["at"]]
    assert [f["t"] for f in ran_] == [208.6, 228.6] and len(dead) == 4
    assert ran_[1]["u"] == round(START + 229, 2) and ran_[1]["keys"] == "a"  # at the death, not at its late post
    assert {f["at"] for f in dead if f not in ran_} <= {"0.4 s before his death", "his death"}
    assert next(f["t"] for f in dead if f["at"] == "his death") == 309.7  # no such view: as before
