"""A server drill whose connect did not land gets CS2 restarted into the server, at most twice
(review 1797519256: the server was up 7 s before the session, he never reached the map in 102 s)."""
from __future__ import annotations

import json
import unittest
from pathlib import Path
from typing import ClassVar
from unittest import mock

import pytest
import test_practice_peeks  # its fixtures; a module import, so its tests are not collected twice here

from coach import cs2ctl, history, launch, peekserver, rejoin, serverdrills
from coach import practice as P

A = {"drill": "peeks", "server": "s", "ready_t": 1000.0, "started": 1007.0, "how": "steam"}
OFF = {"seen_map": False}


@pytest.fixture
def srv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(serverdrills, "folder", lambda drill: tmp_path)
    return tmp_path


def _joined(dest: Path, sid: str = "s") -> None:
    (dest / "ready.json").write_text(json.dumps({"session": sid, "t": 1020.0, "joined": True}))


def test_due_45_s_after_the_server_was_up(srv: Path) -> None:
    assert not rejoin.due(A, OFF, 1007.0 + rejoin.REJOIN_S - 1)  # counted from the later of ready and start
    assert rejoin.due(A, OFF, 1007.0 + rejoin.REJOIN_S)
    assert not rejoin.due(A, {"seen_map": True}, 2000.0)  # on the map
    assert not rejoin.due(A | {"server": None}, OFF, 2000.0)  # its console fallback
    assert not rejoin.due(A | {"ready_t": None}, OFF, 2000.0)  # the server never came up
    assert not rejoin.due(A | {"how": "e2e"}, OFF, 2000.0)  # the bot e2e: no CS2 of his
    assert not rejoin.due(A | {"rejoins": rejoin.TRIES, "rejoin_t": 1.0}, OFF, 9999.0)  # twice is all
    _joined(srv)
    assert not rejoin.due(A, OFF, 2000.0)  # in: loading the map


def test_after_a_cold_start_or_a_restart_cs2_gets_longer(srv: Path) -> None:
    assert not rejoin.due(A | {"how": "launched"}, OFF, 1007.0 + rejoin.REJOIN_S)
    assert rejoin.due(A | {"how": "launched"}, OFF, 1007.0 + rejoin.RESTART_S)
    once = A | {"rejoins": 1, "rejoin_t": 1100.0}
    assert not rejoin.due(once, OFF, 1100.0 + rejoin.REJOIN_S)
    assert rejoin.due(once, OFF, 1100.0 + rejoin.RESTART_S)


def test_if_stuck_restarts_cs2_into_the_server(srv: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[object] = []
    monkeypatch.setattr(rejoin, "stop_joins", lambda: calls.append("stop"))
    monkeypatch.setattr(cs2ctl, "quit_cs2", lambda: calls.append("quit") or True)
    monkeypatch.setattr(launch, "launch_server", lambda t: calls.append(t) or "launched")
    saved: list[dict] = []
    a = dict(A, started=0.0, ready_t=0.0)
    assert rejoin.if_stuck(a, OFF, lambda x: saved.append(dict(x)))
    assert calls == ["stop", "quit", {"server": "peeks"}]
    assert saved[0]["rejoins"] == 1 and saved[0]["rejoin_t"] > 0
    assert not rejoin.if_stuck(a, OFF, saved.append)  # the restart gets its time
    assert not rejoin.if_stuck(A | {"how": "netcon"}, OFF, saved.append) and len(saved) == 1


STOP_JOINS = rejoin.stop_joins  # before conftest stubs it


def test_stop_joins_ends_the_link_loop(monkeypatch: pytest.MonkeyPatch) -> None:
    run = mock.Mock()
    monkeypatch.setattr(rejoin, "subprocess", mock.Mock(run=run))
    STOP_JOINS()
    run.assert_called_once_with(["pkill", "-f", "coach.launch --join"], check=False)


class PeeksRejoinTest(unittest.TestCase):
    """practice's tick restarts CS2 for a peeks session stuck off its map, twice, then leaves it."""

    SERVER_T: ClassVar[dict] = test_practice_peeks.ReplayPeeksTest.SERVER_T
    CONSOLE_T: ClassVar[dict] = test_practice_peeks.ReplayPeeksTest.CONSOLE_T

    def setUp(self) -> None:
        test_practice_peeks.ReplayPeeksTest.setUp(self)  # type: ignore[arg-type]  (its fixtures, not its tests)
        self.restarts: list[dict] = []
        for p in [mock.patch.object(P, "_launch", lambda t: "steam"),
                  mock.patch.object(serverdrills, "seen_at", lambda drill, sid: None),
                  mock.patch.object(rejoin, "stop_joins", lambda: None),
                  mock.patch.object(cs2ctl, "quit_cs2", lambda: True),
                  mock.patch.object(launch, "launch_server", lambda t: self.restarts.append(t) or "launched")]:
            p.start()
            self.addCleanup(p.stop)

    def back(self, s: float) -> None:
        a = P._load_active()
        a["started"] -= s
        a["ready_t"] -= s
        if a.get("rejoin_t"):
            a["rejoin_t"] -= s
        P._save_active(a)

    def test_two_restarts_then_dropped_with_their_count(self) -> None:
        P.start("peeks")
        P.tick()
        self.assertEqual(self.restarts, [])  # not yet 45 s
        self.back(rejoin.REJOIN_S)
        P.tick()
        self.back(rejoin.RESTART_S)
        P.tick()
        self.back(rejoin.RESTART_S - 1)
        P.tick()
        self.assertEqual(self.restarts, [{"server": "peeks"}] * 2)  # no third (then: coach.offline)
        self.assertEqual(P._load_active()["how"], "steam")
        P.abort()
        row = history.load()[-1]
        self.assertEqual((row["why"], row["evidence"]["rejoins"]), ("no_join", 2))

    def test_no_server_no_restart(self) -> None:
        self.ready = False
        with mock.patch.object(peekserver, "start", lambda drill, mp: False):
            P.start("peeks")
        self.assertIsNone(P._load_active()["ready_t"])
        P.tick()
        self.assertEqual(self.restarts, [])


if __name__ == "__main__":
    unittest.main()
