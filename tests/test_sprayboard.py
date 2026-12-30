"""coach.sprayboard: Recoil Master's sprays split at each board change (idea 1798655993-4)."""
from __future__ import annotations

from pathlib import Path

import pytest
from test_rmladder import T0, inputs
from test_sessionreview import env  # noqa: F401  (the fixture)
from test_sprayframes import RM_REC, spray

from coach import reviewframes, videogaps
from coach import rmladder as R
from coach import sessionreview as S
from coach import sprayboard as SB
from coach import sprayframes as SF
from coach import sprayholds as SH


def run(first: int, hits: str, gun: str = "m4a1", of: int = 30, board: bool = True) -> list[dict]:
    """A stretch: "c" a clean spray, "m" one bullet short."""
    return [spray(first + i, gun, 75, of - (h == "m"), of, board=board and not i, u=T0 + first + i)
            for i, h in enumerate(hits)]


RS = (run(0, "ccccc", board=False) + run(10, "c") + run(20, "mmcmmm") + run(30, "ccccm")
      + run(40, "ccccc", "m4a1_silencer", 20))


def test_stretches_and_the_biggest_drop() -> None:
    short = spray(50, "m4a1", 75, 10, 10, board=True)  # a change before a short one starts the next stretch
    by = SB.stretches(RS + [short] + run(60, "cc", board=False))
    assert [len(s) for s in by["m4a1", 75]] == [5, 1, 6, 5, 2]
    assert SB.entry(by["m4a1", 75][2], 7) == {"at_s": 7, "full": 6, "clean": 1, "longest_without_clean": 3}
    assert SB.entry(by["m4a1", 75][0], None)["longest_without_clean"] == 0
    r, was, now = SB.drop(RS)  # the one-spray stretch is no side of a change
    assert r["t"] == 20 and (len(was), len(now)) == (5, 6)
    assert SB.drop(run(0, "mmmmm", board=False) + run(10, "ccccc")) is None and SB.drop([]) is None


def test_a_clean_worst_gives_its_still_to_the_drop() -> None:
    evs = SF.events(RS)
    said = [(e["u"] - T0, e["tier"], e["at"]) for e in evs]
    assert [(u, t) for u, t, _ in said] == [(20, 0), (33, 1), (44, 1)]  # the M4A4's worst is that spray: once
    assert "M4A4" in said[0][2] and "the worst of his 17" in said[0][2]
    later = run(0, "ccccc", board=False) + run(10, "mmccc") + run(20, "m", "m4a1", 30, False)
    later = [spray(-9, "m4a1", 75, 10, 30, u=T0 - 9)] + later + run(40, "ccccc", "m4a1_silencer", 20)
    drop = SF.events(later)[-1]
    assert drop["u"] == T0 + 10 and drop["tier"] == 0
    assert "after the board change that cost most (5 of 6 clean before, 3 of 6 after)" in drop["at"]
    assert len(SF.events(run(0, "c"))) == 1  # his only spray stays, clean or not
    assert len(SF.events(run(0, "cc"))) == 1  # both clean, no drop: the best alone


def test_the_brief_times_them_in_the_video(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    mkv = tmp_path / "v.mkv"
    monkeypatch.setattr(S, "find_video", lambda rec: mkv)
    monkeypatch.setattr(reviewframes, "duration", lambda f: 900.0)
    monkeypatch.setattr(reviewframes, "video_start", lambda f, d: T0 - 100)
    monkeypatch.setattr(videogaps, "read", lambda f: [])
    out = SH.stretches(RM_REC, RS)
    assert out["stretches_note"] == SH.STRETCHES
    assert [s["at_s"] for s in out["stretches"]["M4A4 75%"]] == [100, 110, 120, 130]
    monkeypatch.setattr(S, "find_video", lambda rec: None)
    assert SH.stretches(RM_REC, RS)["stretches"]["M4A1-S 75%"] == [
        {"at_s": None, "full": 5, "clean": 5, "longest_without_clean": 0}]


def test_sprays_carry_the_board_changes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    rows = [{"t": T0 + t, "gun": "ak47", "bt": 75, "in": n, "of": of, "off": off, "hold_s": None, "inner": None}
            for t, n, of, off in ((1, 30, 30, 0), (2, 0, 1, 0), (3, 30, 30, 0), (4, 30, 30, 0), (5, 30, 30, 2))]
    monkeypatch.setattr(R, "rows", lambda *a: rows)
    monkeypatch.setattr(R, "says", lambda *a: [])
    rec = RM_REC | {"evidence": {"wins": [[T0, T0 + 100]]}}
    out = SF.sprays(rec, [inputs(tmp_path / "i.csv.gz", [])])[0]
    assert [r["board"] for r in out] == [False, True, False, True]  # a miss at the board; SESS counted two
