"""tools/peekserver/e2e.py's checks of a finished session (and the peek drill's own), its test demos (found; coach.recording
reads them) and the lock it must not run into. Everything it drives is faked (the rest:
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

from coach import cs2ctl, peekreplay, recording, serverdrills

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
        a = {"server": "sid", "date": "2026-12-15", "kept": True}
        rows = [{"session": "sid", "spot": 1, "result": "timeout_afk", "won": False, "hp": 1, "armor": 0},
                {"session": "sid", "spot": 1, "result": "won", "won": True, "head_first": False, "counted": False,
                 "engage": 0.4, "away": ["idle"], "away_s": 13.0, "hp": 300, "armor": 100},
                {"session": "sid", "spot": 1, "result": "won", "won": True, "head_first": True, "counted": True,
                 "hp": 300, "armor": 100},
                {"session": "sid", "event": "complete", "cleared": 1, "spots": 1}]
        (self.tmp / "tracker.json").write_text(json.dumps({"sessions": [
            {"drill": "peeks", "date": "2026-12-15", "value": 50.0, "evidence": {"log": {"ended": "complete"}}}]}))
        (self.tmp / "ledger.json").write_text(json.dumps({"entries": [{"kind": "credit"}]}))
        with mock.patch.object(serverdrills, "rows", return_value=rows):
            demo = self.tmp / "cs2test_peekreplay_1.dem"
            demo.write_bytes(b"x" * (E2E.DEMO_MIN_B + 1))
            with mock.patch.object(recording, "readable", return_value=True) as reads, \
                    mock.patch.object(recording, "one_round", return_value=True) as one:
                out = E2E.checks("peeks", a, self.tmp, True, True, [demo])
        reads.assert_called_once_with(demo)
        one.assert_called_once_with(demo)
        self.assertEqual(len(out), 19)
        self.assertTrue(all(ok for _, ok in out), out)

    def test_nothing_happened_fails(self) -> None:
        with mock.patch.object(serverdrills, "rows") as rows:
            out = E2E.checks("peeks", {}, self.tmp, False, False, [])
        rows.assert_not_called()
        self.assertFalse(any(ok for _, ok in out))


class PeekChecksTest(unittest.TestCase):
    def test_peek_checks_on_the_reps(self) -> None:
        sturdy = dict(zip(("hp", "armor"), peekreplay.STURDY))
        good = [{"spot": 1, "result": "timeout_afk", "away": ["idle"], "away_s": 4.0, "hp": 1, "armor": 0},
                {"spot": 1, "result": "won", "engage": "saw you", "won": True, "head_first": False, "counted": False,
                 "away": ["idle"], "away_s": 13.1, **sturdy},
                {"spot": 1, "result": "won", "won": True, "head_first": True, "counted": True, **sturdy}]
        self.assertTrue(all(ok for _, ok in peekreplay.test_checks(good)))
        failed = lambda rs: [n for n, ok in peekreplay.test_checks(rs) if not ok]  # noqa: E731
        self.assertEqual(failed(good[:2] + [{**good[2], "counted": False}]),  # a head-first win not counted
                         ["a head-first win counted and cleared its spot (one win a spot)", "only head-first or one-shot wins counted"])
        self.assertEqual(failed(good[:2]), ["a body-first win was not counted: its spot came up again",
                                            "a head-first win counted and cleared its spot (one win a spot)"])
        self.assertEqual(failed([*good, {"spot": 1, "result": "lost", **sturdy}]),  # the counted win did not clear it
                         ["a head-first win counted and cleared its spot (one win a spot)"])
        self.assertEqual(failed([good[0], {**good[1], "counted": True}, good[2]]),  # a body-first win counted
                         ["a body-first win was not counted: its spot came up again", "only head-first or one-shot wins counted"])
        awp = {"spot": 2, "result": "won", "won": True, "head_first": False, "one_shot": True, "counted": True, **sturdy}
        self.assertEqual(failed([*good, awp]), [])  # a body shot that killed (an AWP) counts
        self.assertEqual(failed([*good, {**awp, "counted": False}]), ["only head-first or one-shot wins counted"])
        self.assertFalse(peekreplay.test_checks([good[0], {**good[1], "spot": 2}])[-2][1])  # the afk rep moved on
        self.assertFalse(any(ok for _, ok in peekreplay.test_checks([{"won": False}])))
        hp = "rep start HP: the away rep at 1 HP, no armor (Game.Fragile, as the real drill), the rest sturdy"
        self.assertEqual(failed([{**good[0], "hp": 100, "armor": 87}, *good[1:]]), [hp])  # Fragile did not take
        self.assertEqual(failed([*good[:2], {**good[2], "hp": None}]), [hp])  # no HP read: an old plugin


class DemoTest(TempTest):
    def test_own_demos_are_this_runs_test_demos(self) -> None:
        for n in ("cs2test_a_1.dem", "cs2test_a_0.dem", "cs2coach_a_1.dem", "cs2test_a_1.txt"):
            (self.tmp / n).write_bytes(b"x")
        os.utime(self.tmp / "cs2test_a_0.dem", (100, 100))  # an older run's
        with mock.patch.object(recording, "_csgo", return_value=self.tmp):
            self.assertEqual(E2E.own_demos(1000), [self.tmp / "cs2test_a_1.dem"])
        self.assertEqual(E2E.own_demos(1000), [])  # no server installed (conftest: _csgo None)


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
