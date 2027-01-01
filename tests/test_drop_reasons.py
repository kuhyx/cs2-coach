"""Why a server drill dropped before its map (review 1797519256): its server never came up
(no_server), it was up but he never joined (no_join), or he joined and quit before CS2 showed the
map (quit_before_map). The evidence keeps when the server was ready and when he joined."""
from __future__ import annotations

import json
import unittest
from pathlib import Path
from typing import ClassVar
from unittest import mock

import pytest
import test_practice_peeks  # its fixtures; a module import, so its tests are not collected twice here

from coach import history, peekserver, serverdrills
from coach import practice as P


def _ready(dest: Path, sid: str, t: float, joined: bool = False) -> None:
    (dest / "ready.json").write_text(json.dumps({"session": sid, "map": "de_dust2", "t": t, "joined": joined}))


def test_seen_at_is_the_sessions_ready_time(tmp_path: Path) -> None:
    assert serverdrills.seen_at("peeks", "s", tmp_path) is None  # no ready.json
    _ready(tmp_path, "s", 100.5)
    assert serverdrills.seen_at("peeks", "s", tmp_path) == 100.5
    assert serverdrills.seen_at("peeks", "other", tmp_path) is None
    (tmp_path / "ready.json").write_text(json.dumps({"session": "s", "t": "soon"}))
    assert serverdrills.seen_at("peeks", "s", tmp_path) is None


def test_presence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(serverdrills, "folder", lambda drill: tmp_path)
    a = {"drill": "peeks", "server": "s", "ready_t": 90.0}
    _ready(tmp_path, "s", 90.0)
    assert serverdrills.presence(a) == {"server_ready": True, "ready_t": 90.0, "joined": False, "joined_t": None,
                                       "rejoins": 0, "offline_t": None}
    _ready(tmp_path, "s", 95.0, joined=True)
    assert serverdrills.presence(a)["joined_t"] == 95.0
    assert serverdrills.presence(a | {"joined_t": 92.0})["joined_t"] == 92.0  # his first join kept
    assert serverdrills.presence({"drill": "peeks", "server": None, "ready_t": None}) == \
        {"server_ready": False, "ready_t": None, "joined": False, "joined_t": None, "rejoins": 0,
         "offline_t": None}
    assert serverdrills.presence(a | {"rejoins": 2})["rejoins"] == 2


def _end(tmp: Path, ev: dict | None, why: str = "dropped", drill: str = "peeks") -> dict:
    act = tmp / "active.json"
    act.write_text(json.dumps({"drill": drill, "date": "2026-12-17", "started": 1.0, "server": None}))
    row = history.record(act, why, lambda a: ev)  # type: ignore[arg-type,return-value]
    assert row is not None
    return row


def test_history_names_why_it_never_reached_the_map(tmp_path: Path) -> None:
    off = {"seen_map": False, "server_ready": True, "ready_t": 9.0, "joined": False, "joined_t": None}
    assert _end(tmp_path, off | {"server_ready": False, "ready_t": None})["why"] == "no_server"
    row = _end(tmp_path, off)
    assert row["why"] == "no_join" and row["evidence"] == off | {"how": None, "ended_by": None}  # coach.startstages
    assert _end(tmp_path, off | {"joined": True, "joined_t": 12.0})["why"] == "quit_before_map"
    assert _end(tmp_path, off | {"seen_map": True})["why"] == "dropped"  # on the map: left it, not this
    assert _end(tmp_path, {"seen_map": False}, drill="strafe")["why"] == "dropped"  # no server drill session
    assert _end(tmp_path, off, why="stale")["why"] == "stale"


class PeeksDropTest(unittest.TestCase):
    """The peeks drill's session keeps when its server was up and when he joined."""

    SERVER_T: ClassVar[dict] = test_practice_peeks.ReplayPeeksTest.SERVER_T
    CONSOLE_T: ClassVar[dict] = test_practice_peeks.ReplayPeeksTest.CONSOLE_T

    def setUp(self) -> None:
        test_practice_peeks.ReplayPeeksTest.setUp(self)  # type: ignore[arg-type]  (its fixtures, not its tests)
        self.srv = self.tmp / "srv"

        def wait_ready(drill: str, sid: str) -> bool:
            if self.ready:
                _ready(self.srv, sid, 1000.0)
            return self.ready
        p = mock.patch.object(peekserver, "wait_ready", wait_ready)
        p.start()
        self.addCleanup(p.stop)

    def ended(self) -> dict:
        P.abort()
        return history.load()[-1]

    def test_never_joined(self) -> None:
        a = P.start("peeks")
        self.assertEqual(a["ready_t"], 1000.0)
        ev = P.evidence(a)
        self.assertEqual((ev["server_ready"], ev["joined"]), (True, False))
        self.assertEqual(self.ended()["why"], "no_join")

    def test_joined_then_quit_before_the_map(self) -> None:
        a = P.start("peeks")
        _ready(self.srv, a["server"], 1010.0, joined=True)
        P.tick()
        self.assertEqual(P._load_active()["joined_t"], 1010.0)
        _ready(self.srv, a["server"], 1050.0, joined=True)  # a rejoin (or a hot reload)
        P.tick()
        self.assertEqual(P._load_active()["joined_t"], 1010.0)
        row = self.ended()
        self.assertEqual((row["why"], row["evidence"]["joined_t"], row["evidence"]["ready_t"]),
                         ("quit_before_map", 1010.0, 1000.0))

    def test_server_never_up(self) -> None:
        self.ready = False
        a = P.start("peeks")
        self.assertIsNone(a["ready_t"])
        self.assertEqual(self.ended()["why"], "no_server")

    def test_ready_without_its_time_is_still_ready(self) -> None:
        with mock.patch.object(serverdrills, "seen_at", lambda drill, sid: None):
            a = P.start("peeks")
        self.assertEqual(a["ready_t"], a["started"])


if __name__ == "__main__":
    unittest.main()
