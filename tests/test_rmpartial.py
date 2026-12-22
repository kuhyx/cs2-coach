"""coach.rmpartial: a short spray session asks for its rung and keeps it, logging no drill."""
from __future__ import annotations

import time
import unittest
from datetime import date
from unittest import mock

import test_practice  # its fixtures; a module import, so its tests are not collected twice here
from test_rmladder import SPRAY

from coach import gui_data as G
from coach import practice as P
from coach import rmgun as RG
from coach.launch import PracticeError


class PartialTest(unittest.TestCase):
    """Review 1797789708: 59 minutes ended short saved no confirmed rung."""

    def setUp(self) -> None:
        test_practice.PracticeTest.setUp(self)  # type: ignore[arg-type]  (its fixtures, not its tests)
        P._save_active({"drill": "spray", "started": time.time() - 600, "date": date.today().isoformat(),
                        "how": "netcon", "map": "recoil_master", "id": 3100869952, "mode": None, "server": None,
                        "minutes": 30, "stage": "run"})
        log = {"ladder": {"ak47": 2, "m4a1": 0, "m4a1_silencer": 0}, "rung": 2}
        self.ev = {"verified": False, "countable": True, "active_min": 4, "shots": 40, "score": 2,
                   "ask_score": True, "log": log}

    def finish(self, value: object = None) -> dict:
        with mock.patch.object(P, "evidence", return_value=self.ev):
            return P.finish(value)

    def test_asks_then_keeps_the_confirmed_rung(self) -> None:
        with self.assertRaises(PracticeError) as e:
            self.finish()
        self.assertEqual((e.exception.code, e.exception.detail["score"]), ("score", 2))
        self.assertEqual(P._load_active()["stage"], "run")  # not frozen: cancel and it runs on
        self.assertFalse(RG.PTR.exists())
        out = self.finish("3")
        self.assertEqual((out["logged"], out["credited"]), (None, 4))
        self.assertEqual(RG.load(SPRAY)["ak47"], 3)
        self.assertEqual(G.load_tracker()["sessions"], [])  # the drill stays open for the day
        self.assertIsNone(P._load_active())

    def test_confirmed_as_measured(self) -> None:
        self.finish(2)
        self.assertEqual(RG.load(SPRAY), {"ak47": 2, "m4a1": 0, "m4a1_silencer": 0})

    def test_a_bad_value_is_refused(self) -> None:
        with self.assertRaises(G.BadRequest):
            self.finish("x")
        self.assertIsNotNone(P._load_active())

    def test_nothing_credited_asks_nothing(self) -> None:
        self.ev |= {"countable": False}
        with self.assertRaises(PracticeError) as e:
            self.finish()
        self.assertEqual(e.exception.code, "unverified")
