"""tools/peekserver/e2e.py's checks of a finished session, its test demos (found, and read by
demoparser2) and the lock it must not run into. Everything it drives is faked (the rest:
test_peek_e2e.py).
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from coach import cs2ctl, recording, serverdrills

REPO = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("peekserver_e2e_checks", REPO / "tools" / "peekserver" / "e2e.py")
E2E = importlib.util.module_from_spec(_SPEC)
with mock.patch.object(sys, "path", list(sys.path)):
    _SPEC.loader.exec_module(E2E)


class TempTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)


class ChecksTest(TempTest):
    def test_a_logged_cleared_session_passes_everything(self) -> None:
        a = {"server": "sid", "date": "2026-12-15"}
        rows = [{"session": "sid", "result": "won", "won": True, "head_first": True, "engage": 0.4},
                {"session": "sid", "event": "complete", "cleared": 1, "spots": 1}]
        (self.tmp / "tracker.json").write_text(json.dumps({"sessions": [
            {"drill": "peeks", "date": "2026-12-15", "value": 100.0, "evidence": {"log": {"ended": "complete"}}}]}))
        (self.tmp / "ledger.json").write_text(json.dumps({"entries": [{"kind": "credit"}]}))
        with mock.patch.object(serverdrills, "rows", return_value=rows):
            demo = self.tmp / "cs2test_peekreplay_1.dem"
            demo.write_bytes(b"x" * (E2E.DEMO_MIN_B + 1))
            with mock.patch.object(E2E, "demo_reads", return_value=True) as reads:
                out = E2E.checks("peeks", a, self.tmp, True, True, [demo])
        reads.assert_called_once_with(demo)
        self.assertEqual(len(out), 12)
        self.assertTrue(all(ok for _, ok in out), out)

    def test_nothing_happened_fails(self) -> None:
        with mock.patch.object(serverdrills, "rows") as rows:
            out = E2E.checks("peeks", {}, self.tmp, False, False, [])
        rows.assert_not_called()
        self.assertFalse(any(ok for _, ok in out))


class DemoTest(TempTest):
    def test_own_demos_are_this_runs_test_demos(self) -> None:
        for n in ("cs2test_a_1.dem", "cs2test_a_0.dem", "cs2coach_a_1.dem", "cs2test_a_1.txt"):
            (self.tmp / n).write_bytes(b"x")
        os.utime(self.tmp / "cs2test_a_0.dem", (100, 100))  # an older run's
        with mock.patch.object(recording, "_csgo", return_value=self.tmp):
            self.assertEqual(E2E.own_demos(1000), [self.tmp / "cs2test_a_1.dem"])
        self.assertEqual(E2E.own_demos(1000), [])  # no server installed (conftest: _csgo None)


    def test_demo_reads_unless_demoparser_fails(self) -> None:
        demo = self.tmp / "cs2test_spraydrill_1.dem"
        with mock.patch("demoparser2.DemoParser") as parser:
            self.assertTrue(E2E.demo_reads(demo))
            parser.assert_called_once_with(str(demo))
            parser.return_value.parse_event.assert_called_once_with("weapon_fire")
            parser.return_value.parse_event.side_effect = Exception("EntityNotFound")
            self.assertFalse(E2E.demo_reads(demo))
            parser.return_value.parse_event.side_effect = KeyboardInterrupt
            with self.assertRaises(KeyboardInterrupt):  # Ctrl-C still stops the run
                E2E.demo_reads(demo)
        demo.write_bytes(b"demo")
        self.assertFalse(E2E.demo_reads(demo))  # a header at most: demoparser2 panics, still False


class LockTest(TempTest):
    def said(self, journal: str) -> str:
        with mock.patch.object(E2E.subprocess, "run", return_value=mock.Mock(stdout=journal)) as run:
            out = E2E.guard_said()
        self.assertIn(E2E.GUARD_UNIT, run.call_args[0][0])
        return out

    def test_guard_said_reads_its_latest_verdict(self) -> None:
        self.assertEqual(self.said(""), "")
        self.assertEqual(self.said("Started Lock\nWARNING not locking yet: owed; no lock until 11:00\n"
                                   "WARNING locking: minutes owed (0/40 min)\nINFO queued behind x\n"),
                         "locking: minutes owed (0/40 min)")

    def refuse(self, said: str, run_s: float = 600) -> str | None:
        with mock.patch.object(E2E, "guard_said", return_value=said):
            return E2E.lock_refusal(run_s, now=datetime(2026, 12, 15, 10, 40))

    def test_lock_refusal(self) -> None:
        self.assertIn("lock is up", self.refuse("locking: minutes owed (0/40 min)"))
        self.assertIn("11:00", self.refuse("not locking yet: owed; no lock until 11:00", 1500))
        self.assertIsNone(self.refuse("not locking yet: owed; no lock until 11:00", 600))
        self.assertIsNone(self.refuse("not locking: practiced and nothing owed"))
        self.assertIsNone(self.refuse(""))

    def test_refusal(self) -> None:
        with mock.patch.object(E2E, "REAL_ACTIVE", self.tmp / "active.json"), \
                mock.patch.object(cs2ctl, "cs2_running", return_value=True), \
                mock.patch.object(E2E, "lock_refusal", return_value="lock") as lock:
            self.assertIsNone(E2E.refusal(60))  # neither his CS2 nor a lock blocks the bot run
            (self.tmp / "active.json").write_text("{}")
            self.assertIn("session is running", E2E.refusal(60))
        lock.assert_not_called()
