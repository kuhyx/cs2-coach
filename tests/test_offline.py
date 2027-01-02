"""A server drill he never got into moves to its offline version once coach.rejoin's restarts are
spent (pick 1797519256-3: a stuck server gave him nothing to play)."""
from __future__ import annotations

import time
import unittest
from pathlib import Path
from typing import ClassVar
from unittest import mock

import pytest
import test_practice_peeks  # its fixtures; a module import, so its tests are not collected twice here

from coach import (
    cs2ctl,
    history,
    launch,
    offline,
    peekserver,
    recording,
    rejoin,
    serverdrills,
)
from coach import practice as P

SPENT = {"drill": "peeks", "server": "s", "ready_t": 1000.0, "started": 1007.0, "how": "steam",
         "rejoins": rejoin.TRIES, "rejoin_t": 1100.0}
OFF = {"seen_map": False}
MIRAGE = {"map": "de_mirage", "id": None, "mode": None, "modes": None, "exec": "cs2coach_peeks_de_mirage",
          "cmd": "game_type 0; game_mode 0; map de_mirage"}


@pytest.fixture
def srv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(serverdrills, "folder", lambda drill: tmp_path)
    return tmp_path


def test_due_once_the_last_restart_had_its_time(srv: Path) -> None:
    assert not offline.due(SPENT, OFF, 1100.0 + rejoin.RESTART_S - 1)
    assert offline.due(SPENT, OFF, 1100.0 + rejoin.RESTART_S)
    assert not offline.due(SPENT | {"rejoins": rejoin.TRIES - 1}, OFF, 9999.0)  # coach.rejoin's turn
    assert not offline.due(SPENT, {"seen_map": True}, 9999.0)
    assert not offline.due(SPENT | {"server": None}, OFF, 9999.0)  # on its console version already
    assert not offline.due(SPENT | {"ready_t": None}, OFF, 9999.0)
    assert not offline.due(SPENT | {"how": "e2e"}, OFF, 9999.0)
    assert not offline.due(SPENT | {"offline_t": 2000.0}, OFF, 9999.0)  # once
    (srv / "ready.json").write_text('{"session": "s", "t": 1200.0, "joined": true}')
    assert not offline.due(SPENT, OFF, 9999.0)  # in: loading the map


@pytest.fixture
def calls(srv: Path, monkeypatch: pytest.MonkeyPatch) -> list[object]:
    out: list[object] = []
    monkeypatch.setattr(rejoin, "stop_joins", lambda: out.append("stop_joins"))
    monkeypatch.setattr(peekserver, "stop", lambda: out.append("server_stop"))
    monkeypatch.setattr(cs2ctl, "set_session_cfg", lambda e: out.append(("cfg", e)))
    monkeypatch.setattr(cs2ctl, "quit_cs2", lambda: out.append("quit") or True)
    monkeypatch.setattr(recording, "start", lambda: out.append("video"))
    return out


def test_a_refused_target_is_tried_once(calls: list[object], monkeypatch: pytest.MonkeyPatch) -> None:
    def nocfg(d: dict, server: bool = True) -> dict:
        raise launch.PracticeError("nocfg", "cs2coach_peeks_{map}")
    monkeypatch.setattr(launch, "target", nocfg)
    a, saved = dict(SPENT, ready_t=0.0, started=0.0, rejoin_t=0.0), []
    assert offline.if_stuck(a, OFF, lambda d: {"id": d}, saved.append)
    assert a["offline_t"] and a["server"] == "s" and calls == ["stop_joins"]
    assert not offline.if_stuck(a, OFF, lambda d: {"id": d}, saved.append)


def test_a_cs2_that_will_not_close_leaves_it(calls: list[object], monkeypatch: pytest.MonkeyPatch) -> None:
    def stuck(t: dict) -> str:
        raise launch.PracticeError("restart")
    monkeypatch.setattr(launch, "target", lambda d, server=True: dict(MIRAGE))
    monkeypatch.setattr(launch, "launch", stuck)
    a = dict(SPENT, ready_t=0.0, started=0.0, rejoin_t=0.0)
    assert offline.if_stuck(a, OFF, lambda d: {"id": d}, lambda x: None)
    assert (a["how"], a["server"], a["map"]) == ("failed", None, "de_mirage")


class PeeksOfflineTest(unittest.TestCase):
    """practice's tick: two restarts into the server, then the offline map with his peek cfg."""

    SERVER_T: ClassVar[dict] = test_practice_peeks.ReplayPeeksTest.SERVER_T
    CONSOLE_T: ClassVar[dict] = test_practice_peeks.ReplayPeeksTest.CONSOLE_T

    def setUp(self) -> None:
        test_practice_peeks.ReplayPeeksTest.setUp(self)  # type: ignore[arg-type]  (its fixtures, not its tests)
        self.restarts: list[dict] = []
        self.launched: list[dict] = []
        for p in [mock.patch.object(P, "_launch", lambda t: "steam"),
                  mock.patch.object(serverdrills, "seen_at", lambda drill, sid: None),
                  mock.patch.object(rejoin, "stop_joins", lambda: None),
                  mock.patch.object(cs2ctl, "quit_cs2", lambda: True),
                  mock.patch.object(launch, "launch_server", lambda t: self.restarts.append(t) or "launched"),
                  mock.patch.object(launch, "target", lambda d, server=True: dict(MIRAGE)),
                  mock.patch.object(launch, "launch", lambda t: self.launched.append(t) or "launched")]:
            p.start()
            self.addCleanup(p.stop)

    def back(self, s: float) -> None:
        a = P._load_active()
        for k in ("started", "ready_t", "rejoin_t"):
            if a.get(k):
                a[k] -= s
        P._save_active(a)

    def test_two_restarts_then_the_offline_map(self) -> None:
        P.start("peeks")
        for s in (rejoin.REJOIN_S, rejoin.RESTART_S, rejoin.RESTART_S - 30):
            self.back(s)
            P.tick()
        self.assertEqual((len(self.restarts), self.launched, self.stopped), (2, [], []))
        self.back(30)
        P.tick()
        a = P._load_active()
        self.assertEqual(self.launched, [MIRAGE])
        self.assertEqual((a["server"], a["map"], a["exec"], a["how"]), (None, "de_mirage", "cs2coach_peeks_de_mirage", "launched"))
        self.assertTrue(a["offline_t"] and self.stopped)  # the server is stopped
        self.assertIn("start", self.video)  # his video starts now (no first rep on the server will)
        self.back(600)
        P.tick()
        self.assertEqual((len(self.restarts), len(self.launched)), (2, 1))  # no more
        P.on_gsi({"provider": {"steamid": "1"}, "map": {"name": "de_mirage", "mode": "casual", "phase": "live"},
                  "player": {"steamid": "1", "activity": "playing"}})
        a = P._load_active()
        self.assertTrue(a["cfg_sent"])  # his peek cfg, once the map is up
        ev = P.evidence(a)
        self.assertTrue(ev["seen_map"] and ev["offline_t"] and ev["server_ready"])
        P.abort()
        row = history.load()[-1]
        self.assertEqual((row["server"], row["map"], row["evidence"]["rejoins"]), (None, "de_mirage", 2))
        self.assertEqual((row["evidence"]["how"], row["evidence"]["ended_by"]), ("steam", "lock"))  # as it started, not its offline relaunch (coach.startstages)
        self.assertEqual(row["evidence"]["offline_t"], a["offline_t"])

    def test_a_hotkey_switch_gets_its_grace_from_the_fallback(self) -> None:
        a = {"how": "hotkey", "started": time.time() - 3600, "offline_t": time.time()}
        self.assertFalse(P._relaunch_if_stuck(a, {"seen_map": False}))


def test_the_dead_servers_demo_is_not_kept(tmp_path: Path) -> None:
    demo = tmp_path / "cs2coach_peekreplay_20261217_155415.dem"
    demo.write_bytes(b"x")
    assert recording.kept({"rows": [], "evidence": {"shots": 40, "offline_t": 1.0}}, demo) is None
    assert not demo.exists()


if __name__ == "__main__":
    unittest.main()
