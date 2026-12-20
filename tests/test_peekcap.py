"""The peeks e2e's plugin clock is only a cap (coach.peektest.PLUGIN_MINUTES)."""
import unittest

from coach import peektest


class CapTest(unittest.TestCase):
    def test_the_cap_is_far_past_what_the_cases_need_and_inside_the_e2e_timeout(self) -> None:
        # TestCovered ends a session at 222-292 game s (103 sessions, 2026-12-20): a 5 or 6 min cap cut 35 % of them short
        self.assertGreaterEqual(peektest.PLUGIN_MINUTES * 60, 2 * 292)
        # tools/peekserver/e2e.py waits MINUTES + SLACK_S (180 s): the cap fits it at a game 2.4 times slower than TIMESCALE
        self.assertLessEqual(peektest.PLUGIN_MINUTES * 60 / (peektest.TIMESCALE / 2.4), peektest.MINUTES * 60 + 180)


if __name__ == "__main__":
    unittest.main()
