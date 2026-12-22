"""coach.peekpark: the peek drill's later-lap cap (plugins/PeekReplay/Park.cs) and its self-test check."""
from __future__ import annotations

import unittest

from coach import peekpark
from coach.paths import ROOT

PARK_CS = (ROOT / "plugins" / "PeekReplay" / "Park.cs").read_text()


def rep(spot: int, lap: int, counted: bool = False, **kw) -> dict:
    return {"spot": spot, "lap": lap, "result": "won" if counted else "lost", "counted": counted, **kw}


class Constants(unittest.TestCase):
    def test_match_the_plugin(self) -> None:
        self.assertIn(f"LaterCap = {peekpark.LATER_CAP}, MovingCap = {peekpark.MOVING_CAP}, "
                      f"MovingReps = {peekpark.MOVING_REPS}, TestCap = {peekpark.TEST_CAP};", PARK_CS)


class Replay(unittest.TestCase):
    def test_lap_1_never_parks(self) -> None:
        self.assertEqual(peekpark.replay([rep(1, 1)] * 20, cap=3), ([None] * 20, True))

    def test_the_cap_th_later_rep_parks_across_laps_unless_cleared(self) -> None:
        reps = [rep(1, 2), rep(1, 2, True), rep(1, 3), rep(2, 3, True), rep(2, 3, True)]
        self.assertEqual(peekpark.replay(reps, need=2, cap=3), ([None, None, "reps", None, None], True))
        cleared = [rep(1, 2), rep(1, 2, True), rep(1, 2, True)]
        self.assertEqual(peekpark.replay(cleared, need=2, cap=3)[0], [None, None, None])

    def test_moving_first_shots_park_and_away_reps_count_nothing(self) -> None:
        late = {"stop": "release", "stop_ms": 40}
        reps = [rep(1, 2, moving=True), rep(1, 2, result="timeout_afk"), rep(1, 2, **late), rep(1, 2, stop="release",
                stop_ms=200), rep(1, 2, moving=True), rep(1, 2, moving=True)]
        self.assertEqual(peekpark.replay(reps)[0], [None, None, None, None, None, "moving"])

    def test_a_parked_spot_played_again_fails_until_all_are_parked(self) -> None:
        self.assertFalse(peekpark.replay([rep(1, 2), rep(1, 2)], cap=1)[1])
        both = [rep(1, 1), rep(2, 1), rep(1, 2), rep(2, 3), rep(1, 4)]
        self.assertEqual(peekpark.replay(both, cap=1), ([None, None, "reps", "reps", "reps"], True))


class Said(unittest.TestCase):
    def test_a_park_is_one_word_and_one_number(self) -> None:
        self.assertTrue(peekpark.said(rep(1, 1, slump_parked=True, hud_park="PARKED 6")))
        self.assertFalse(peekpark.said(rep(1, 1, slump_parked=True)))
        self.assertTrue(peekpark.said(rep(1, 1)))
        self.assertFalse(peekpark.said(rep(1, 1, hud_park="PARKED 6")))


class Checks(unittest.TestCase):
    def test_logged_as_the_rule(self) -> None:
        reps = [rep(1, 1), rep(1, 2), rep(1, 2), rep(1, 2, parked_reason="reps", hud_park="PARKED 3"), rep(2, 2)]
        self.assertEqual(peekpark.checks(reps), [(peekpark.CHECK, True)])
        self.assertEqual(peekpark.checks(reps[:3]), [(peekpark.CHECK, False)])
        for said in (None, "B vs Catwalk parked: 3 reps"):
            reps[3]["hud_park"] = said
            self.assertEqual(peekpark.checks(reps), [(peekpark.CHECK, False)])
        reps[3]["hud_park"] = "PARKED 3"
        reps[3]["parked_reason"] = None
        self.assertEqual(peekpark.checks(reps), [(peekpark.CHECK, False)])


if __name__ == "__main__":
    unittest.main()
