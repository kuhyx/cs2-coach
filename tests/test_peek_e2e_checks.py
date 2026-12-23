"""tools/peekserver/e2e.py's checks of a finished session, its test demos (found; coach.recording
reads them) and the lock it must not run into. Everything it drives is faked (the rest:
test_peek_e2e.py).
"""
from __future__ import annotations

import dataclasses
import importlib.util
import json
import os
import subprocess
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
    def test_a_logged_timed_out_session_passes_everything(self) -> None:
        a = {"server": "sid", "date": "2026-12-15", "kept": True}
        rows = [{"session": "sid", "event": "skip", "skipped": 2, "label": "x (skip me)", "reason": "e2e self-skip"},
                {"session": "sid", "spot": 1, "result": "won", "won": True, "head_first": True},
                {"session": "sid", "event": "timeup", "lap": 2}]
        (self.tmp / "tracker.json").write_text(json.dumps({"sessions": [
            {"drill": "peeks", "date": "2026-12-15", "value": 100.0, "evidence": {"log": {"ended": "timeup"}}}]}))
        (self.tmp / "ledger.json").write_text(json.dumps({"entries": [{"kind": "credit"}]}))
        sd = serverdrills.DRILLS["peeks"]  # its own checks: test_peektest.py
        own = dataclasses.replace(sd, selftest=dataclasses.replace(sd.selftest, checks=lambda reps: [("own", bool(reps))]))
        with mock.patch.object(serverdrills, "rows", return_value=rows), \
                mock.patch.dict(serverdrills.DRILLS, {"peeks": own}):
            demo = self.tmp / "cs2test_peekreplay_1.dem"
            demo.write_bytes(b"x" * (E2E.DEMO_MIN_B + 1))
            with mock.patch.object(recording, "readable", return_value=True) as reads, \
                    mock.patch.object(recording, "one_round", return_value=True) as one:
                out = E2E.checks("peeks", a, self.tmp, True, True, [demo])
        reads.assert_called_once_with(demo)
        one.assert_called_once_with(demo)
        self.assertEqual(len(out), 15)
        self.assertTrue(all(ok for _, ok in out), out)

    def test_more_maps_ends_complete_after_lap_1(self) -> None:
        a = {"server": "sid", "date": "2026-12-15", "kept": True}
        rows = [{"session": "sid", "spot": 1, "lap": 1, "result": "won", "won": True, "head_first": True},
                {"session": "sid", "event": "complete", "lap": 1}]
        seen: list = []
        sd = serverdrills.DRILLS["peeks"]
        own = dataclasses.replace(sd, selftest=dataclasses.replace(sd.selftest, checks=lambda reps, **kw: seen.append(kw) or []))
        with mock.patch.object(serverdrills, "rows", return_value=rows), \
                mock.patch.dict(serverdrills.DRILLS, {"peeks": own}):
            out = dict(E2E.checks("peeks", a, self.tmp, True, True, [], more_maps=True))
            self.assertTrue(out["the plugin ended the session: complete"])
            self.assertFalse(dict(E2E.checks("peeks", a, self.tmp, True, True, []))["the plugin ended the session: timeup"])
        self.assertEqual(seen, [{"more_maps": True}, {}])

    def test_nothing_happened_fails(self) -> None:
        with mock.patch.object(serverdrills, "rows") as rows:
            out = E2E.checks("peeks", {}, self.tmp, False, False, [])
        rows.assert_not_called()
        self.assertFalse(any(ok for _, ok in out))


class SkipCheckTest(unittest.TestCase):
    def test_the_self_skip_wrote_one_row_and_no_rep(self) -> None:
        skip = {"event": "skip", "skipped": 13, "label": "stop 13, D", "reason": "e2e self-skip"}
        good = [{"result": "clean", "stop": 12}, skip, {"result": "clean", "stop": 13}]
        self.assertTrue(all(ok for _, ok in E2E._C.skip_checks(good)))
        self.assertEqual([ok for _, ok in E2E._C.skip_checks(good[:1])], [False, False, False])   # never skipped
        self.assertEqual([ok for _, ok in E2E._C.skip_checks([*good, {"result": "x", "skipped": 1}])], [True, False, True])
        self.assertEqual([ok for _, ok in E2E._C.skip_checks(good[:2])], [True, True, False])   # the session stood still
        again = [{"result": "win", "label": "stop 13, D"}]   # the skipped spot's: fine before the skip, not after it
        self.assertTrue(all(ok for _, ok in E2E._C.skip_checks(again + good)))
        self.assertEqual([ok for _, ok in E2E._C.skip_checks(good + again)], [True, False, True])
        self.assertEqual([ok for _, ok in E2E._C.skip_checks([*good, skip])], [False, True, True])   # skipped twice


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
        with mock.patch.object(subprocess, "run", return_value=mock.Mock(stdout=journal)) as run:
            out = E2E.guard_said()
        self.assertIn(E2E.GUARD_UNIT, run.call_args[0][0])
        return out

    def test_guard_said_reads_its_latest_verdict(self) -> None:
        self.assertEqual(self.said(""), "")
        self.assertEqual(self.said("Started Lock\nWARNING not locking yet: owed; no lock until 11:00\n"
                                   "WARNING locking: minutes owed (0/40 min)\nINFO queued behind x\n"),
                         "locking: minutes owed (0/40 min)")

    def refuse(self, said: str, run_s: float = 600) -> str | None:
        with mock.patch.object(E2E._C, "guard_said", return_value=said):
            return E2E.lock_refusal(run_s, now=datetime(2026, 12, 15, 10, 40))

    def test_lock_refusal(self) -> None:
        self.assertIn("lock is up", self.refuse("locking: minutes owed (0/40 min)"))
        self.assertIn("11:00", self.refuse("not locking yet: owed; no lock until 11:00", 1500))
        self.assertIsNone(self.refuse("not locking yet: owed; no lock until 11:00", 600))
        self.assertIsNone(self.refuse("not locking: practiced and nothing owed"))
        self.assertIsNone(self.refuse(""))
