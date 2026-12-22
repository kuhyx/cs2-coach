"""coach.dmrun: the DM session's running moving share on the strip and a bell on each moving first shot."""
from __future__ import annotations

import unittest
from unittest import mock

from coach import dmhint, dmrun, dmvideo, dmwarn


def tap(n: int, mv: float | None, moving_n: int = 0, **kw: object) -> dict:
    return {"first_shots": n, "moving_pct": mv, "moving_n": moving_n, **kw}


class RunningTest(unittest.TestCase):
    def test_from_the_tenth_first_shot(self) -> None:
        self.assertIsNone(dmrun.running(tap(9, 40.0)))
        self.assertIsNone(dmrun.running(tap(10, None)))
        self.assertIsNone(dmrun.running({"first_shots": 20, "moving_pct": 40.0}))  # "hs": no moving_n
        self.assertEqual(dmrun.running(tap(10, 10.0)), "Moving first shots 10 % (≤ 15)")
        self.assertEqual(dmrun.running(tap(10, 15.0)), "Moving first shots 15 % (≤ 15)")
        self.assertEqual(dmrun.running(tap(12, 40.9)), "Moving first shots 41 % (≤ 15): stop before you click")
        # the strip names his fault already: no second "stop" on it
        self.assertEqual(dmrun.running(tap(20, 40.9, recent={"moving_pct": 40.0})), "Moving first shots 41 % (≤ 15)")

    def test_on_the_strip_after_the_fault(self) -> None:
        rules = tap(20, 30.0, 6, recent={"n": 20, "moving_pct": 20.0, "counter_pct": 50.0, "fault": "ad", "fault_n": 4})
        with mock.patch.object(dmvideo, "look", return_value=None):
            self.assertEqual(dmhint.hint({"drill": "dm", "started": 0.0}, {"seen_map": True, "rules": rules}, now=10.0),
                             "Shooting mid-strafe 4/20")  # one sentence
            self.assertEqual(dmhint.hint({"drill": "dm", "started": 1.0}, {"seen_map": True, "rules": tap(20, 30.0, 6)}, now=10.0),
                             "Moving first shots 30 % (≤ 15): stop before you click")
        self.assertEqual(dmhint.warning(tap(10, 20.0)), "Moving first shots 20 % (≤ 15): stop before you click")


class BellTest(unittest.TestCase):
    def test_a_bell_each_time_his_moving_first_shots_grew(self) -> None:
        with mock.patch.object(dmwarn, "_play") as play:
            dmrun.bell(1.0, None)  # "hs": none
            self.assertFalse(dmrun.STATE.exists())
            dmrun.bell(1.0, 0)  # on the map, none yet: noted, silent
            dmrun.bell(1.0, 0)
            play.assert_not_called()
            dmrun.bell(1.0, 1)
            dmrun.bell(1.0, 1)  # the next poll (or the app's gui): heard already
            dmrun.bell(1.0, 3)  # two in one poll: one bell
            self.assertEqual(play.call_args_list, [mock.call(dmrun.SHOT)] * 2)
            dmrun.bell(2.0, 2)  # a new session: counted from 0
            self.assertEqual(play.call_count, 3)
            dmrun.bell(3.0, 0)
            self.assertEqual(play.call_count, 3)

    def test_a_broken_state_counts_from_zero(self) -> None:
        dmrun.STATE.parent.mkdir(parents=True, exist_ok=True)
        with mock.patch.object(dmwarn, "_play") as play:
            dmrun.STATE.write_text("[")
            dmrun.bell(1.0, 1)
            dmrun.STATE.write_text("[]")
            dmrun.bell(1.0, 1)
            self.assertEqual(play.call_count, 2)

    def test_hint_rings_on_the_map_not_once_scored(self) -> None:
        ev = {"seen_map": True, "rules": tap(4, 50.0, 2)}
        with mock.patch.object(dmrun, "bell") as bell, mock.patch.object(dmvideo, "look", return_value=None):
            self.assertIsNone(dmhint.hint({"drill": "dm", "started": 5.0}, ev, now=10.0))
            dmhint.hint({"drill": "dm", "started": 5.0, "stage": "score"}, ev, now=20.0)
        bell.assert_called_once_with(5.0, 2)
