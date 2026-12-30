"""coach.strafeflowblock: a run into something is counted, not judged (idea 1798649965-2)."""
from __future__ import annotations

import unittest

from coach import strafeflow as F
from coach import strafeflowblock as B
from coach import strafeflowtarget as T
from tests.test_strafeflow import own, stop

SAID = "2 runs blocked, not judged (ran into something)"


class BlockedTest(unittest.TestCase):
    def test_the_rows_count_reaches_the_score_and_the_review_s_line(self) -> None:
        g = F.score([{**stop("clean", 1), "blocked": 1}, {"t": 200.0, "event": "timeup", "blocked": 2}])
        self.assertEqual((g["blocked"], g["stops"]), (2, 1))  # one after the last stop: the end row's
        self.assertIn(SAID, T.line(g) or "")

    def test_a_session_from_before_has_none_and_says_nothing(self) -> None:
        g = F.score([stop("clean", 1), {"t": 200.0, "event": "complete"}])
        self.assertNotIn("blocked", g)
        self.assertIsNone(B.line(g))
        self.assertIsNone(B.line({}))

    def test_the_self_test_keeps_the_field(self) -> None:
        self.assertIn("blocked", F.TEST_FIELDS)
        self.assertEqual(B.stats(own())["blocked"], 1)


if __name__ == "__main__":
    unittest.main()
