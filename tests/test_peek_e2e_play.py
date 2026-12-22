"""tools/peekserver/e2e.py's play loop and its mid-session hot reload (the rest: test_peek_e2e.py)."""
from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import practice as P
from coach import (
    serverdrills,
)

REPO = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("peekserver_e2e_play", REPO / "tools" / "peekserver" / "e2e.py")
E2E = importlib.util.module_from_spec(_SPEC)
# Run as a script, the repo root is not on sys.path: the harness puts it there itself.
with mock.patch.object(sys, "path", [p for p in sys.path if Path(p or ".").resolve() != REPO]) as _path:
    _SPEC.loader.exec_module(E2E)
    _INSERTED = _path[0]


def spot(weapon: str, health: int | None, label: str = "") -> dict:
    return {"label": label, "me": {"weapon": weapon}, "killer": {"health": health}}


class TempTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)


class PlayTest(TempTest):

    def test_no_server_returns_at_once(self) -> None:
        said: list[str] = []
        a = {"server": None, "map": "de_dust2", "how": "launched"}
        with mock.patch.object(P, "start", return_value=a), mock.patch.object(P, "tick") as tick:
            self.assertIs(E2E.play("peeks", 60, say=said.append), a)
        tick.assert_not_called()
        self.assertEqual(said, ["session None started on de_dust2 (launched)"])

    def test_ticks_until_the_session_is_logged(self) -> None:
        said: list[str] = []
        r1 = {"spot": 0, "result": "won", "head_first": True, "secs": 2.5, "my_hits": 3}
        r2 = {"event": "timeup", "lap": 2}
        active = mock.Mock(exists=mock.Mock(side_effect=[True, True, False]))
        with mock.patch.object(P, "start", return_value={"server": "sid", "map": "de_dust2", "how": "e2e"}), \
                mock.patch.object(P, "ACTIVE", active), mock.patch.object(P, "on_gsi") as gsi, \
                mock.patch.object(P, "tick") as tick, \
                mock.patch.object(serverdrills, "rows", side_effect=[[r1], [r1, r2]]) as rows, \
                mock.patch.object(E2E, "hot_reload", side_effect=[None, 1.0]) as reload, \
                mock.patch.object(E2E, "settle") as settle, mock.patch.object(E2E.time, "sleep") as sleep:
            a = E2E.play("peeks", 600, say=said.append)
        settle.assert_called_once_with("peeks", a, [r1, r2], 1.0, said.append)  # rewritten, its took.json read once more
        self.assertEqual(reload.call_args_list, [mock.call("peeks", a, [r1], None, said.append),
                                                 mock.call("peeks", a, [r1, r2], None, said.append)])
        rows.assert_called_with("peeks", "sid")
        self.assertEqual(gsi.call_args_list, [mock.call(E2E.gsi_post("de_dust2"))] * 2)
        self.assertEqual(tick.call_count, 2)
        self.assertEqual(sleep.call_args_list, [mock.call(E2E.RELOAD_TICK_S), mock.call(E2E.TICK_S)])
        self.assertEqual(said[1:], ['  {"spot": 0, "result": "won", "head_first": true, "secs": 2.5}',
                                    '  {"lap": 2, "event": "timeup"}'])  # each line once


class HotReloadTest(TempTest):
    def setUp(self) -> None:
        super().setUp()
        self.dir = self.tmp / "game" / "csgo" / "peekreplay"
        self.dir.mkdir(parents=True)
        self.dll = self.tmp / "game/csgo/addons/counterstrikesharp/plugins/PeekReplay/PeekReplay.dll"
        self.dll.parent.mkdir(parents=True)
        self.dll.write_bytes(b"MZ")
        for p in [mock.patch.object(serverdrills, "server_root", return_value=self.tmp),
                  mock.patch.object(serverdrills, "folder", return_value=self.dir)]:
            p.start()
            self.addCleanup(p.stop)

        self.rows = [{"t": 10.0, "result": "won"}, {"t": 11.0, "event": "complete"}]

    def state(self, s: str, mtime: float) -> None:
        f = self.dir / "state.json"
        f.write_text(s)
        os.utime(f, (mtime, mtime))

    def took(self, s: str, mtime: float) -> None:
        f = self.dir / "took.json"
        f.write_text(s)
        os.utime(f, (mtime, mtime))

    def test_waits_for_kept_state_then_rewrites_the_dll(self) -> None:
        said: list[str] = []
        a: dict = {"server": "s"}
        self.assertIsNone(E2E.hot_reload("peeks", a, self.rows, None, said.append))  # no state.json yet
        self.state('{"session": "old", "state": 0}', 50)
        self.assertIsNone(E2E.hot_reload("peeks", a, [], None, said.append))  # no rep yet
        self.assertIsNone(E2E.hot_reload("peeks", a, self.rows, None, said.append))  # another session's
        self.state("{half", 12)
        self.assertIsNone(E2E.hot_reload("peeks", a, self.rows, None, said.append))  # half written
        self.state('{"session": "s", "state": 1}', 5)  # older than the rep's row: a rep that changed nothing
        with mock.patch.object(E2E.time, "time", return_value=10.5):
            self.assertIsNone(E2E.hot_reload("peeks", a, self.rows, None, said.append))  # its marks are not up long enough
        os.utime(self.dll, (1, 1))
        # counted from the first rep: at 4 times the speed another rep lands before each check (flow, 2026-12-22)
        rows = [*self.rows, {"t": 49.9, "result": "won"}]
        with mock.patch.object(E2E.time, "time", return_value=50.0):
            self.assertEqual(E2E.hot_reload("peeks", a, rows, None, said.append), 50.0)
        self.assertGreater(self.dll.stat().st_mtime, 1)  # rewritten: CounterStrikeSharp reloads it
        self.assertEqual(self.dll.read_bytes(), b"MZ")
        self.assertEqual((a, said), ({"server": "s"}, ["hot reload: the plugin's DLL rewritten mid-session"]))

    def test_kept_when_the_new_plugin_runs_with_what_it_took_back(self) -> None:
        said: list[str] = []
        a: dict = {}
        self.took('{"session": "s", "took": null, "state": {"stop": 0}}', 40)  # its load before the reload
        self.assertEqual(E2E.hot_reload("peeks", a, self.rows, 50.0, said.append), 50.0)
        self.state('{"state": {"stop": 2}}', 51)  # the old plugin judged a rep after the rewrite: no matter
        self.took("{half", 52)
        self.assertEqual(E2E.hot_reload("peeks", a, self.rows, 50.0, said.append), 50.0)
        self.assertEqual(a, {})
        self.took('{"session": "s", "took": {"stop": 2}, "state": {"stop": 2}}', 53)
        E2E.hot_reload("peeks", a, self.rows, 50.0, said.append)
        self.assertEqual((a, said), ({"kept": True}, ["hot reload: kept his spot and counts"]))
        self.took('{"session": "s", "took": null, "state": {"stop": 0}}', 70)
        E2E.hot_reload("peeks", a, self.rows, 50.0, said.append)  # judged once
        self.assertEqual(a, {"kept": True})

    def test_lost_when_it_starts_over_or_took_nothing_back(self) -> None:
        for took in ('{"took": {"stop": 2}, "state": {"stop": 0}}', '{"took": null, "state": {"stop": 0}}',
                     '{"took": null, "state": null}'):
            said: list[str] = []
            a: dict = {}
            self.took(took, 60)
            self.assertEqual(E2E.hot_reload("peeks", a, self.rows, 50.0, said.append), 50.0)
            self.assertEqual((a, said), ({"kept": False}, ["hot reload: LOST his spot and counts"]))

    def test_settle_reads_took_json_after_the_session_ended(self) -> None:
        said: list[str] = []
        a: dict = {}
        self.took('{"session": "s", "took": {"stop": 1}, "state": {"stop": 1}}', 53)  # with the last rep's row
        with mock.patch.object(E2E._R.time, "sleep") as sleep:
            E2E.settle("peeks", a, self.rows, 50.0, said.append)
        sleep.assert_not_called()
        self.assertEqual((a, said), ({"kept": True}, ["hot reload: kept his spot and counts"]))

    def test_settle_gives_up_with_no_verdict(self) -> None:
        said: list[str] = []
        a: dict = {}
        self.took('{"session": "s", "took": null, "state": {"stop": 0}}', 40)  # from before the rewrite
        with mock.patch.object(E2E._R.time, "time", side_effect=[100.0, 100.5, 102.5]), \
                mock.patch.object(E2E._R.time, "sleep") as sleep:
            E2E.settle("peeks", a, self.rows, 50.0, said.append)
        self.assertEqual(sleep.call_count, 1)
        self.assertEqual((a, said), ({}, []))  # no "kept": the check fails
