"""coach.rmask: a verified spray session asks for its rung however it ends."""
from __future__ import annotations

import json
import os
import time
import unittest
from datetime import date
from unittest import mock

import test_practice  # its fixtures; a module import, so its tests are not collected twice here
from test_rmladder import SPRAY

from coach import gui_data as G
from coach import history
from coach import practice as P
from coach import rmask as A
from coach import rmgun as RG
from coach.launch import PracticeError


class AskTest(unittest.TestCase):
    """Review 1797797687: verified (33 of 32 min), ended "dropped", the rung lost."""

    def setUp(self) -> None:
        test_practice.PracticeTest.setUp(self)  # type: ignore[arg-type]  (its fixtures, not its tests)
        self.start()
        log = {"ladder": {"ak47": 4, "m4a1": 0, "m4a1_silencer": 0}, "rung": 4}
        self.ev = {"verified": True, "countable": True, "active_min": 33, "shots": 400, "score": 4,
                   "ask_score": True, "log": log}

    def start(self, drill: str = "spray") -> None:
        P._save_active({"drill": drill, "started": time.time() - 600, "date": date.today().isoformat(),
                        "how": "netcon", "map": "recoil_master", "id": 3100869952, "mode": None, "server": None,
                        "minutes": 30, "stage": "run"})

    def abort(self) -> None:
        with mock.patch.object(P, "evidence", return_value=self.ev):
            P.abort()

    def test_an_abort_asks_and_the_answer_moves_the_gun(self) -> None:
        RG.save(SPRAY, {"log": {"ladder": {"ak47": 2, "m4a1": 0, "m4a1_silencer": 0}}})
        os.utime(RG.PTR, (1, 1))  # saved before this session
        self.abort()
        self.assertEqual(history.load()[-1]["why"], "dropped")
        q = G.state()["rung_ask"]
        self.assertEqual((q["question"], q["gun"], q["why"], q["minutes"], q["initial"]),
                         ("Highest rung cleared?", "AK-47", "dropped", 33, 4))
        self.assertEqual(q["choices"][0], {"value": 2, "label": "none"})
        self.assertEqual(q["choices"][1], {"value": 3, "label": "AK-47 10% mode 3, dot 2"})
        self.assertEqual((len(q["choices"]), q["choices"][-1]["value"]), (59, 60))
        with self.assertRaises(PracticeError) as e:  # the app's next start of it waits for the answer
            G.apply("start", {"drill": "spray"})
        self.assertEqual(e.exception.code, "rung")
        G.apply("spray_rung", {"value": "3"})
        self.assertEqual(RG.load(SPRAY), {"ak47": 3, "m4a1": 0, "m4a1_silencer": 0})
        self.assertIsNone(A.pending())
        with self.assertRaises(G.BadRequest):
            G.apply("spray_rung", {"value": 3})  # nothing asked any more

    def test_a_frozen_score_prompt_then_abort_asks_too(self) -> None:
        a = P._load_active()
        P._save_active(a | {"stage": "score", "evidence": self.ev | {"log": None}})  # no measured ladder
        P.abort()
        q = A.pending()
        self.assertEqual((q["initial"], q["choices"][0]["value"]), (0, 0))
        self.assertEqual(q["choices"][1]["label"], "AK-47 10% mode 3, dot 3, impacts on")

    def test_stale_asks(self) -> None:
        a = P._load_active()
        P._save_active(a | {"started": time.time() - P.MAX_SESSION - 5})
        with mock.patch.object(P, "evidence", return_value=self.ev):
            P.tick()
        self.assertEqual(A.pending()["why"], "stale")

    def test_logged_partial_unverified_or_another_drill_ask_nothing(self) -> None:
        for why in A.SAVED:
            A.keep({"drill": "spray"}, self.ev, why)
        A.keep({"drill": "spray"}, self.ev | {"verified": False}, "dropped")
        A.keep({"drill": "spray"}, None, "dropped")
        A.keep({"drill": "nades"}, self.ev, "dropped")
        self.assertFalse(A.PENDING.exists())
        A.keep({"drill": "nope"}, self.ev, "dropped")  # no such drill: logged, never raised
        self.assertFalse(A.PENDING.exists())

    def test_all_cleared_asks_nothing(self) -> None:
        RG.save(SPRAY, {"log": {"ladder": dict.fromkeys(("ak47", "m4a1", "m4a1_silencer"), 60)}})
        A.keep({"drill": "spray"}, self.ev, "dropped")
        self.assertFalse(A.PENDING.exists())

    def test_a_later_saved_rung_makes_it_moot(self) -> None:
        A.keep({"drill": "spray"}, self.ev, "dropped")
        q = json.loads(A.PENDING.read_text())
        A.PENDING.write_text(json.dumps(q | {"ended": q["ended"] - 100}))
        RG.save(SPRAY, {"log": {"ladder": {"ak47": 5, "m4a1": 0, "m4a1_silencer": 0}}})
        self.assertIsNone(A.pending())
        self.assertFalse(A.PENDING.exists())

    def test_bad_answers_and_other_starts(self) -> None:
        A.keep({"drill": "spray"}, self.ev, "dropped")
        for v in ("x", None, 61, -1):
            with self.assertRaises(G.BadRequest):
                A.answer(v)
        self.assertFalse(A.apply("start", {"drill": "nades"}))  # another drill starts as ever
        self.assertTrue(A.apply("spray_rung", {"value": 0}))  # "none": the pointer as it was
        self.assertEqual(RG.load(SPRAY)["ak47"], 0)
        self.assertFalse(A.apply("start", {"drill": "spray"}))
