"""coach.recording: video and demo of every practice session (no real CS2: conftest fences it)."""
from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from coach import recording as R


@pytest.fixture
def sent(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    out: list[list[str]] = []
    monkeypatch.setattr(R, "_send", lambda cmds: out.append(cmds) or True)
    return out


def test_demo_starts_once_on_the_map(sent: list) -> None:
    a = {"drill": "xhair"}
    assert not R.on_map(a, {"on_map": False})
    assert R.on_map(a, {"on_map": True})
    assert a["demo"].startswith("cs2coach_xhair_")
    assert sent == [[f"record {a['demo']}"]]
    assert not R.on_map(a, {"on_map": True})  # one demo per session
    assert not R.on_map({"drill": "match"}, {"on_map": True})  # Valve's demo comes anyway


def test_no_netcon_no_demo(monkeypatch: pytest.MonkeyPatch) -> None:
    a = {"drill": "strafe"}
    assert not R.on_map(a, {"on_map": True})
    assert "demo" not in a


def test_stop_ends_video_and_demo(sent: list, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr(R.video, "_systemctl", calls.append)
    R.start()
    R.stop({"drill": "xhair", "demo": "cs2coach_xhair_1"})
    R.stop(None)
    assert calls == ["start", "stop", "stop"]
    assert sent == [["stop"]]


def test_collect_moves_finished_demos(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    csgo = tmp_path / "csgo"
    csgo.mkdir()
    old = time.time() - 100
    for name in ("cs2coach_a", "cs2coach_live", "cs2coach_fresh", "match"):
        (csgo / f"{name}.dem").write_text(name)
        if name != "cs2coach_fresh":
            os.utime(csgo / f"{name}.dem", (old, old))
    monkeypatch.setattr(R, "_csgo", lambda: csgo)
    moved = R.collect("cs2coach_live")
    assert [m.name for m in moved] == ["cs2coach_a.dem"]
    assert (R.DRILL_DEMOS / "cs2coach_a.dem").read_text() == "cs2coach_a"
    assert sorted(f.name for f in csgo.iterdir()) == ["cs2coach_fresh.dem", "cs2coach_live.dem", "match.dem"]


def test_collect_without_cs2() -> None:
    assert R.collect() == []


def test_csgo_from_the_steam_library(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.undo()
    monkeypatch.setattr(R.paths, "cs2_dir", lambda: tmp_path)
    assert R._csgo() == tmp_path / "game" / "csgo"
    monkeypatch.setattr(R.paths, "cs2_dir", lambda: None)
    assert R._csgo() is None


def test_commands_go_over_netcon(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.undo()  # conftest's fence on _send
    got: list[list[str]] = []
    monkeypatch.setattr(R.cs2ctl, "netcon", lambda cmds: got.append(cmds) or True)
    assert R._send(["stop"])
    assert got == [["stop"]]
