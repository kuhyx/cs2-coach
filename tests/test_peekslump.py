"""coach.peekslump: the peek drill's park of a lost spot (plugins/PeekReplay/Slump.cs) and its self-test check."""
from __future__ import annotations

import unittest

from coach import peekslump
from coach.paths import ROOT

SLUMP_CS = (ROOT / "plugins" / "PeekReplay" / "Slump.cs").read_text()


def rep(spot: int, lap: int = 1, win: bool = False, **kw) -> dict:
    return {"spot": spot, "lap": lap, "result": "won" if win else "lost", "stage_win": win, **kw}


class Constants(unittest.TestCase):
    def test_match_the_plugin(self) -> None:
        self.assertIn(f"SlumpReps = {peekslump.SLUMP_REPS}, NoSlump = {peekslump.NO_SLUMP};", SLUMP_CS)


class Replay(unittest.TestCase):
    def test_the_nth_lost_rep_in_a_row_parks_and_a_win_starts_again(self) -> None:
        reps = [rep(1)] * 5 + [rep(1, win=True)] + [rep(1)] * 6
        want = [False] * 11 + [True]
        self.assertEqual(peekslump.replay(reps), (want, True))

    def test_counts_are_per_lap_and_spot_and_away_reps_count_nothing(self) -> None:
        reps = [rep(1), rep(2), rep(1, 2), rep(1, result="timeout_afk"), rep(1), rep(2), rep(1, 2)]
        self.assertEqual(peekslump.replay(reps, 2), ([False, False, False, False, True, True, True], True))

    def test_a_parked_spot_played_again_in_its_lap_fails_and_the_next_lap_is_fine(self) -> None:
        self.assertEqual(peekslump.replay([rep(1), rep(1), rep(1)], 2), ([False, True, False], False))
        self.assertTrue(peekslump.replay([rep(1), rep(1), rep(1, 2)], 2)[1])

    def test_the_blocks_cap_on_the_same_rep_is_that_parks(self) -> None:
        self.assertEqual(peekslump.replay([rep(1), rep(1, parked_reason="reps")], 2)[0], [False, False])


class Checks(unittest.TestCase):
    def test_the_self_test_has_the_park_off(self) -> None:
        n = peekslump.SLUMP_REPS
        reps = [rep(1)] * (n + 2) + [rep(2)]
        self.assertEqual(peekslump.checks(reps), [(peekslump.CHECK, True)])
        self.assertEqual(peekslump.checks([]), [(peekslump.CHECK, False)])  # no rows
        reps[n]["slump_parked"] = True  # parked in a test that has it off
        self.assertEqual(peekslump.checks(reps), [(peekslump.CHECK, False)])

    def test_rows_by_the_rule_at_a_threshold(self) -> None:
        reps = [rep(1), rep(1, slump_parked=True), rep(1)]
        self.assertEqual(peekslump.checks(reps, 2), [(peekslump.CHECK, False)])  # replayed after its park
        self.assertEqual(peekslump.checks(reps[:2], 2), [(peekslump.CHECK, True)])


if __name__ == "__main__":
    unittest.main()
