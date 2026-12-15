"""coach.recording: video and demo of every practice session (no real server: conftest fences it)."""
from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from coach import recording as R


def test_start_and_stop_the_video(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr(R.video, "_systemctl", calls.append)
    R.start()
    R.stop()
    assert calls == ["start", "stop"]


def test_collect_moves_finished_demos(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    csgo = tmp_path / "csgo"
    csgo.mkdir()
    old = time.time() - 100
    for name in ("cs2coach_a", "cs2coach_fresh", "cs2test_a", "match"):
        (csgo / f"{name}.dem").write_text(name)
        if name != "cs2coach_fresh":
            os.utime(csgo / f"{name}.dem", (old, old))
    monkeypatch.setattr(R, "_csgo", lambda: csgo)
    assert R.collect(server_up=True) == []  # GOTV may still write
    moved = R.collect()
    assert [m.name for m in moved] == ["cs2coach_a.dem"]
    assert (R.DRILL_DEMOS / "cs2coach_a.dem").read_text() == "cs2coach_a"
    assert sorted(f.name for f in csgo.iterdir()) == ["cs2coach_fresh.dem", "cs2test_a.dem", "match.dem"]


def test_collect_without_a_server() -> None:
    assert R.collect() == []


def test_csgo_is_the_drill_servers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.undo()
    monkeypatch.setattr(R.serverdrills, "server_home", lambda: tmp_path)
    assert R._csgo() is None  # not installed
    csgo = tmp_path / "cs2-server" / "game" / "csgo"
    csgo.mkdir(parents=True)
    assert R._csgo() == csgo
