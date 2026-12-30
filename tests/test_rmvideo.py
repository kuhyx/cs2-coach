"""coach.rmvideo: the boards in his video, and the pointers walked again with them."""
import subprocess
from pathlib import Path

import pytest

from coach import practice, reviewframes, rmgun, rmspawn, sessionvideo, videogaps
from coach import rmladder as R
from coach import rmvideo as V

RED, GREEN = (230, 110, 130), (170, 220, 60)


def picture(mode: int = 3, size: int = 3, impacts: bool = True, rows: int = 3, col: int = 7) -> bytes:
    px = bytearray(V.W * V.H * 3)

    def hexa(x: int, y: int, rgb: tuple) -> None:
        for j in range(y, y + 13):
            px[3 * (j * V.W + x):3 * (j * V.W + x + 13)] = bytes(rgb) * 13

    for r, lit in zip(range(rows), (mode, size, 2)):
        for c in range(3):
            hexa(190 + 20 * c, 230 + 19 * r, GREEN if lit == c + 1 else RED)
    for i in range(col):
        hexa(700, 180 + 18 * i, GREEN if i == V.IMPACTS and impacts else RED)
    hexa(100, 200, RED)  # a lone one: neither board
    return bytes(px)


def test_read_both_boards() -> None:
    assert V.read(picture(2, 1, False)) == {"mode": 2, "size": 1, "impacts": False}
    assert V.read(picture()) == {"mode": 3, "size": 3, "impacts": True}


def test_read_only_what_is_seen() -> None:
    assert V.read(picture(rows=2)) == {"impacts": True}
    assert V.read(picture(col=6)) == {"mode": 3, "size": 3}
    assert V.read(picture(mode=0)) == {"size": 3, "impacts": True}  # no green in the MODE row
    assert V.read(b"") == {}


def test_frame(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout=b"px"))
    assert V.frame(Path("v.mkv"), 1.0) == b"px"

    def slow(*a: object, **k: object) -> None:
        raise subprocess.TimeoutExpired("ffmpeg", 60)

    monkeypatch.setattr(subprocess, "run", slow)
    assert V.frame(Path("v.mkv"), 1.0) == b""


def spray(t: float, **kw: object) -> dict:
    return {"t": t, "gun": "ak47", "bt": 100, "mode": None, "size": None, "impacts": None, "in": 30, "of": 30,
            "hold_s": 3.0, "off": 0, "clean": True} | kw


def video(monkeypatch: pytest.MonkeyPatch, shown: bytes, dur: float | None = 500.0) -> None:
    monkeypatch.setattr(reviewframes, "duration", lambda m: dur)
    monkeypatch.setattr(reviewframes, "video_start", lambda m, d: 1000.0)
    monkeypatch.setattr(videogaps, "read", lambda m: [])
    monkeypatch.setattr(V, "frame", lambda m, t: shown)


HOLDS = [(1007.0, 1010.0), (2007.0, 2010.0)]


def test_fill_only_the_unread(monkeypatch: pytest.MonkeyPatch) -> None:
    video(monkeypatch, picture(2, 1, False))
    rs = [spray(1010.5, mode=3), spray(2010.5), {"t": 1005.0, "of": 0}]
    assert V.fill(rs, HOLDS, Path("v.mkv")) == 1  # the second is past the video's end
    assert (rs[0]["mode"], rs[0]["size"], rs[0]["impacts"]) == (3, 1, False)
    assert rs[1]["mode"] is None


def test_fill_without_a_length(monkeypatch: pytest.MonkeyPatch) -> None:
    video(monkeypatch, picture(), dur=None)
    assert V.fill([spray(1010.5)], HOLDS, Path("v.mkv")) == 0


def rec(**kw: object) -> dict:
    names = [n for _, n in R.GUNS]
    rungs = {"before": dict.fromkeys(names, 0), "after": dict(zip(names, (1, 0, 0)))}
    return {"drill": "spray", "started": 1000.0, "ended": 1100.0,
            "evidence": {"wins": [[1000.0, 1100.0]], "rungs": rungs}} | kw


@pytest.fixture
def saved(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> list:
    """One clean spray that cleared the AK's first rung at the session's end; what gets saved."""
    out: list = []
    video(monkeypatch, picture(3, 3, False))  # the first rung wants impacts on
    monkeypatch.setattr(sessionvideo, "find", lambda r, f: Path("v.mkv"))
    bt = R.rung(R.at("ak47", 0))[2]
    monkeypatch.setattr(V, "_rows", lambda r: ([spray(1010.5, bt=bt)], HOLDS))
    monkeypatch.setattr(practice, "_drill", lambda i: {"id": i, "metric": "rungs_cleared"})
    monkeypatch.setattr(rmgun, "PTR", tmp_path / "ladder.json")
    monkeypatch.setattr(rmspawn, "cfg_dir", lambda: tmp_path)
    rmgun.save({"metric": "rungs_cleared"}, {"log": {"ladder": {"ak47": 1, "m4a1": 0, "m4a1_silencer": 0}}})
    monkeypatch.setattr(rmgun, "save", lambda d, ev: out.append(ev["log"]["ladder"]))
    return out


def test_a_clear_on_other_settings_is_taken_back(saved: list, tmp_path: Path) -> None:
    r = rec()
    none = {"ak47": 0, "m4a1": 0, "m4a1_silencer": 0}
    assert V.correct(r) == none
    assert saved == [none]
    assert r["evidence"]["rungs"]["after"]["AK-47"] == 0
    assert (tmp_path / "cs2coach_board.cfg").exists()


def test_the_rungs_settings_keep_the_clear(saved: list, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(V, "frame", lambda m, t: picture(1, 3, True))   # button 1: the whole pattern, rmboard.STEPS
    assert V.correct(rec()) is None
    assert saved == []


def test_a_pointer_moved_since_is_left(saved: list, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rmgun, "load", lambda d: {"ak47": 2, "m4a1": 0, "m4a1_silencer": 0})
    assert V.correct(rec()) is None
    assert saved == []


def test_logs_that_no_longer_say_the_same(saved: list, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(V, "_rows", lambda r: ([], []))
    assert V.correct(rec()) is None
    assert saved == []


def test_nothing_to_correct(saved: list, monkeypatch: pytest.MonkeyPatch) -> None:
    assert V.correct(rec(drill="dm")) is None
    assert V.correct(rec(evidence={})) is None  # an old session
    monkeypatch.setattr(sessionvideo, "find", lambda r, f: None)
    assert V.correct(rec()) is None
    monkeypatch.setattr(sessionvideo, "find", lambda r, f: 1 / 0)
    assert V.correct(rec()) is None  # never raises
    assert saved == []


def test_rows_from_the_logs(monkeypatch: pytest.MonkeyPatch) -> None:
    from coach import inputrec, keyrec
    monkeypatch.setattr(keyrec, "logs_since", lambda d, t: [])
    monkeypatch.setattr(inputrec, "INPUTS", Path("/nonexistent"))
    monkeypatch.setattr(R, "log_files", lambda t: [])
    assert V._rows(rec()) == ([], [])
