"""coach.strafeflowmiss: STOP only once he has reached speed; a cue never run on is no stop (review 1797522918)."""
from __future__ import annotations

import unittest

from coach import strafeflow as F
from coach import strafeflowmiss as M
from tests.test_strafeflow import MISS, played, stop


class ScoreTest(unittest.TestCase):
    def test_a_missed_cue_is_no_stop(self) -> None:
        rs = [MISS, stop("clean", 1), {**MISS, "t": 101.0, "missed": 2, "after": 1}, stop("clean", 2),
              {"t": 102.0, "result": "no_move", "clean": False, "stop_ms": None, "streak": 0},  # a row from before
              stop("slow", 0, 400), {"t": 200.0, "event": "complete"}]
        g = F.score(rs)
        self.assertEqual((g["stops"], g["clean"], g["clean_pct"], g["best_streak"], g["cue_missed"], g["results"]),
                         (3, 2, 66.7, 2, 3, {"clean": 2, "slow": 1}))
        self.assertEqual(F.score(rs, [(500.0, 600.0)])["cue_missed"], 0)
        self.assertEqual(F.score([stop("clean", 1)])["cue_missed"], 0)
        self.assertTrue(M.missed(MISS))
        self.assertFalse(M.missed(stop("early", 0)))


class MissChecksTest(unittest.TestCase):
    def failed(self, rs: list[dict]) -> list[str]:
        return [name for name, ok in M.test_checks(rs) if not ok]

    def test_the_self_test_misses_its_first_cue_once(self) -> None:
        good = played()
        self.assertEqual(self.failed(good), [])
        never = ["a cue he never ran on was missed once, no stop judged (no_move)",
                 "then the same cue came again and was run"]
        self.assertEqual(self.failed(good[1:]), never)
        self.assertEqual(self.failed([{**MISS, "after": 1}, *good[1:]]), never[:1])
        self.assertEqual(self.failed([{**MISS, "missed": 2}, *good[1:]]), never[:1])
        self.assertEqual(self.failed([MISS, {**good[1], "dir": "A"}, *good[2:]]), never[1:])
        self.assertEqual(self.failed([MISS, MISS]), never[1:] + ["STOP came only once he was at speed (no early stop)"])
        self.assertEqual(self.failed([*good, {**good[-1], "result": "early"}]),
                         ["STOP came only once he was at speed (no early stop)"])
        self.assertEqual(self.failed([]), [name for name, _ in M.test_checks([])])
        self.assertIn("then the same cue came again and was run", self.failed([MISS, *good[1:]][::-1]))


if __name__ == "__main__":
    unittest.main()
