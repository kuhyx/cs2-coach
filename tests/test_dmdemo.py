"""coach.dmdemo: a POV demo of each DM map, started, stopped and checked through the bound key
(no key reaches his CS2, no real cfg folder: conftest; the real _press and folder run on mocks)."""
from __future__ import annotations

import subprocess
from pathlib import Path
from unittest import mock

import pytest

from coach import dmdemo, dmhint

PRESS, FOLDER = dmdemo._press, dmdemo.folder  # the real ones (conftest stubs them for every test)
A = {"drill": "dm", "started": 1000.0}


@pytest.fixture
def keys(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> list[str]:
    sent: list[str] = []
    monkeypatch.setattr(dmdemo, "_press", lambda cmd: sent.append(cmd) or True)
    monkeypatch.setattr(dmdemo, "folder", lambda: tmp_path)
    return sent


def ev(now: float, *starts: float, on_map: bool = True) -> dict:
    return {"on_map": on_map, "wins": [[1010, now]], "rules": {"maps": [{"start": s} for s in starts]}}


def test_each_map_recorded_checked_and_stopped(keys: list[str], tmp_path: Path) -> None:
    assert dmdemo.follow(A, ev(1020, 1010), 1020) is None
    name = dmdemo._load()["name"]
    assert name.startswith("cs2coach_dm_") and keys == [f"record {name}"]
    assert dmdemo.follow(A, ev(1025, 1010), 1025) is None  # no file yet, not CHECK_S on
    assert dmdemo.follow(A, ev(1031, 1010), 1031) == dmdemo.OFF and keys[-1] == f"record {name}"
    assert dmdemo.follow(A, ev(1035, 1010), 1035) == dmdemo.OFF and len(keys) == 2  # pressed 4 s ago
    (tmp_path / f"{name}.dem").write_bytes(b"x")
    assert dmdemo.follow(A, ev(1045, 1010), 1045) is None and len(keys) == 2
    assert dmdemo.follow(A, ev(1700, 1010, 1650), 1700) is None  # the next map: stop, then its own
    assert keys[-1].startswith("stop\nrecord cs2coach_dm_") and len(dmdemo._load()["names"]) == 2
    assert dmdemo.follow(A, ev(1700, 1010, 1650) | {"wins": [[1010, 1600]]}, 1700) is None  # not live now
    assert dmdemo.follow(A, ev(1800, 1010, 1650, on_map=False), 1800) is None
    assert keys[-1] == "stop" and dmdemo._load()["name"] is None
    dmdemo.follow(A, ev(1805, on_map=False), 1805)
    dmdemo.stop()
    assert len(keys) == 4  # nothing runs: no more stops
    dmdemo.follow(A | {"started": 2000.0}, ev(2010, 2005), 2010)  # the next session starts afresh
    assert dmdemo._load()["started"] == 2000.0 and len(dmdemo._load()["names"]) == 1
    dmdemo.stop()
    assert keys[-1] == "stop" and dmdemo._load()["name"] is None


def test_no_cs2_folder_no_warning(keys: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dmdemo, "folder", lambda: None)
    dmdemo.follow(A, ev(1020, 1010), 1020)
    assert dmdemo.follow(A, ev(1050, 1010), 1050) is None


def test_bad_state() -> None:
    dmdemo.STATE.write_text("{")
    assert dmdemo._load() == {}
    dmdemo.STATE.write_text("[]")
    assert dmdemo._load() == {}


def test_the_hint_says_it(keys: list[str]) -> None:
    dmdemo.follow(A, ev(1020, 1010), 1020)
    out = dmhint.hint(A, ev(1040, 1010) | {"seen_map": True}, 1040)
    assert out is not None and dmdemo.OFF in out


def test_folder(tmp_path: Path) -> None:
    cfg = tmp_path / "game" / "csgo" / "cfg"
    with mock.patch.object(dmdemo.cs2ctl, "cfg_dir", return_value=cfg):
        assert FOLDER() is None
        cfg.mkdir(parents=True)
        assert FOLDER() == cfg.parent
    with mock.patch.object(dmdemo.cs2ctl, "cfg_dir", return_value=None):
        assert FOLDER() is None


def test_press_only_into_cs2_in_front(tmp_path: Path) -> None:
    with mock.patch.object(dmdemo.cs2ctl, "cfg_dir", return_value=None):
        assert PRESS("stop") is False
    run = mock.Mock(side_effect=[mock.Mock(stdout="42\n"), mock.Mock(returncode=0)])
    with mock.patch.object(dmdemo.cs2ctl, "cfg_dir", return_value=tmp_path), \
            mock.patch.object(dmdemo.cs2ctl, "cs2_window", return_value="42"), mock.patch.object(subprocess, "run", run):
        assert PRESS("record x") is True
        assert "record x" in (tmp_path / "cs2coach_next.cfg").read_text()
        assert run.call_args.args[0] == ["xdotool", "key", "Scroll_Lock"]
        run.side_effect = [mock.Mock(stdout="7\n")]  # the app in front: no key
        assert PRESS("stop") is False
        run.side_effect = OSError
        assert PRESS("stop") is False
