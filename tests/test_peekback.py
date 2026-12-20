"""coach.peekpool: a retired spot that loses its recheck comes back first, [1797684198-2]."""
from __future__ import annotations

import unittest

import json
import tempfile
from datetime import date
from pathlib import Path
from unittest import mock

from coach import peekback, peekpool, peekreplay, peektest
from tests.test_peekpool import CLEAN, SPOTS, rows, sess

BODY = [{"label": "S0", "result": "won", "counted": False, "head_first": False}]
MOVING = [{"label": "S0", "result": "won_moving", "counted": False}]
WON, LOST = rows("S0", "won", "won"), rows("S0", "lost", "won", "won")


def two(*more: dict) -> list[dict]:
    return [sess("2026-12-15", CLEAN), sess("2026-12-16", CLEAN), *more]


class Why(unittest.TestCase):
    def test_the_first_rep_that_did_not_count(self) -> None:
        self.assertEqual(peekpool.why(rows("S0", "won", "lost", "won")), "lost")
        self.assertEqual(peekpool.why(rows("S0", "timeout_unseen")), "lost")
        self.assertEqual(peekpool.why(BODY), "won body first")
        self.assertEqual(peekpool.why(MOVING), "won on the move")
        self.assertEqual(peekpool.why([{"label": "S0", "result": "won", "moving": True}]), "won on the move")
        self.assertEqual(peekpool.why([{"label": "S0", "result": "won", "hint": True}]), "won, not counted")


class CameBack(unittest.TestCase):
    def back(self, past: list[dict]) -> dict:
        return peekpool.came_back(["S0", "S1"], past, "de_dust2", 2)

    def test_a_lost_recheck_brings_it_back_with_its_why(self) -> None:
        self.assertEqual(self.back(two(sess("2026-12-18", LOST))), {"S0": "lost"})
        self.assertEqual(self.back(two(sess("2026-12-18", BODY, rows("S0", "won")))), {"S0": "won body first"})
        self.assertEqual(self.back(two(sess("2026-12-18", MOVING))), {"S0": "won on the move"})

    def test_not_retired_before_or_after_is_not_back(self) -> None:
        self.assertEqual(self.back([sess("2026-12-15", CLEAN), sess("2026-12-16", LOST)]), {})  # was never retired
        self.assertEqual(self.back(two()), {})  # retired, not rechecked
        self.assertEqual(self.back(two(sess("2026-12-23", LOST))), {})  # the rest had run out: a plain session
        self.assertEqual(self.back(two(sess("2026-12-18", LOST), sess("2026-12-19", WON))), {})  # played again

    def test_rests_again_only_after_two_clean_sessions(self) -> None:
        past = two(sess("2026-12-18", LOST), sess("2026-12-19", CLEAN))
        self.assertEqual(peekpool.retired(["S0"], past, "de_dust2", "2026-12-20", 2), {})
        past.append(sess("2026-12-20", CLEAN))
        self.assertEqual(peekpool.retired(["S0"], past, "de_dust2", "2026-12-21", 2), {"S0": "2026-12-20"})

    def test_a_recheck_cut_short_with_every_rep_counted_changes_nothing(self) -> None:
        past = two(sess("2026-12-18", rows("S0", "won")))
        self.assertEqual(peekpool.retired(["S0"], past, "de_dust2", "2026-12-19", 2), {"S0": "2026-12-16"})
        self.assertEqual(self.back(past), {})
        # a short session of a spot not rested is as before: it breaks the run
        self.assertEqual(peekpool.retired(["S0"], [sess("2026-12-15", CLEAN), sess("2026-12-16", rows("S0", "won")),
                                                   sess("2026-12-17", CLEAN)], "de_dust2", "2026-12-18", 2), {})
        self.assertEqual(peekpool.retired(["S0"], [sess(None, CLEAN), sess(None, CLEAN)], "de_dust2", "2026-12-18", 2), {})


class Pick(unittest.TestCase):
    def test_it_comes_first_in_the_session_and_in_the_plan(self) -> None:
        past = [sess("2026-12-15", WON, rows("S5", "won", "won")), sess("2026-12-16", WON, rows("S5", "won", "won")),
                sess("2026-12-18", LOST)]
        took, plan = peekpool.pick(SPOTS, "de_dust2", 2, past, "2026-12-19")
        self.assertEqual([s["label"] for s in took][:3], ["S0", "S1", "S2"])
        self.assertEqual(took[0]["back"], "lost")
        self.assertEqual(plan["back"], {"S0": "lost"})
        self.assertEqual(plan["retired"], ["S5"])
        self.assertFalse(any("back" in s for s in took[1:]))
        self.assertEqual(len(took), 12)

    def test_it_stays_inside_the_pool_size_even_past_the_top(self) -> None:
        spots = [{"label": f"S{i}"} for i in range(14)]
        past = [sess("2026-12-15", rows("S13", "won", "won")), sess("2026-12-16", rows("S13", "won", "won")),
                sess("2026-12-18", rows("S13", "lost"))]
        took, plan = peekpool.pick(spots, "de_dust2", 2, past, "2026-12-19")
        self.assertEqual([s["label"] for s in took][:2], ["S13", "S0"])
        self.assertEqual(len(took), 12)


class SelfTest(unittest.TestCase):
    def test_the_seed_rests_nothing_and_brings_the_first_spot_back(self) -> None:
        past = peekback.seed("de_dust2", "S1", date(2026, 12, 19))
        self.assertEqual([p["date"] for p in past], ["2026-12-16", "2026-12-17", "2026-12-18"])
        took, plan = peekpool.pick(SPOTS[:3], "de_dust2", 1, past, "2026-12-19")
        self.assertEqual((took[0]["label"], took[0]["back"], plan["retired"]), ("S1", peekback.WHY, []))
        self.assertEqual(len(peekback.seed("de_dust2", "S1")), 3)

    def test_the_check_wants_the_first_spots_rows_and_only_them(self) -> None:
        def rep(label: str, back: str | None) -> dict:
            return {"label": label, "back_from_rest": back}
        good = [rep("a", "lost"), rep("b", None), rep("a", "lost")]
        self.assertEqual(peekback.checks(good), [(peekback.CHECK, True)])
        self.assertFalse(peekback.checks([*good, rep("b", "lost")])[0][1])
        self.assertFalse(peekback.checks([*good, rep("a", None)])[0][1])
        self.assertFalse(peekback.checks([])[0][1])

    def test_the_stage_seeds_the_first_spot(self) -> None:
        spot = {"label": "S9", "me": {"weapon": "weapon_ak47"}, "killer": {}}
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            src.mkdir()
            (src / f"replay_{peektest.TEST_MAP}.json").write_text(json.dumps([spot]))
            with mock.patch.object(peekreplay, "replay_file", lambda mp, folder=src: folder / f"replay_{mp}.json"):
                opts = peektest.stage(Path(tmp), 1)
                self.assertEqual({r["label"] for s in opts["past"] for r in s["rows"]}, {"S9"})
                self.assertEqual(peektest.stage(Path(tmp), 0)["past"], [])
