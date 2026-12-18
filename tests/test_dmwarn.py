"""coach.dmwarn: the DM moving warning's look every 30 s, its state on disk and its sound."""
from __future__ import annotations

import subprocess
import unittest
from unittest import mock

from coach import dmwarn

PLAY = dmwarn._play  # the real one (conftest silences it for every test)


def mv(pct: float, fault: str = "ad") -> dict:
    """A window whose named fault is pct % of its 20 first shots."""
    return {"n": 20, "moving_pct": pct, "counter_pct": 10.0, "fault": fault, "fault_n": round(pct / 5)}


class HeldTest(unittest.TestCase):
    def test_a_look_every_thirty_seconds(self) -> None:
        with mock.patch.object(dmwarn, "_play") as play:
            self.assertIsNone(dmwarn.held(1.0, None, 10.0))  # fewer than 20 first shots
            self.assertIsNone(dmwarn.held(1.0, mv(50.0), 39.0))  # no look yet
            self.assertEqual(dmwarn.held(1.0, mv(50.0), 40.0), mv(50.0))
            self.assertEqual(dmwarn.held(1.0, mv(30.0), 70.0), mv(30.0))  # still on: no second sound
            self.assertEqual(play.call_count, 1)
            self.assertIsNone(dmwarn.held(1.0, mv(15.0), 100.0))  # at 15 %: cleared
            self.assertEqual(dmwarn.held(2.0, mv(20.0), 101.0), mv(20.0))  # a new session: at once
            self.assertEqual(play.call_count, 2)
            self.assertEqual(dmwarn.held(2.0, mv(20.0, "release"), 131.0), mv(20.0, "release"))  # another fault
            self.assertEqual(play.call_count, 3)

    def test_a_broken_state_starts_over(self) -> None:
        dmwarn.STATE.write_text("[")
        self.assertEqual(dmwarn.held(1.0, mv(20.0), 5.0), mv(20.0))
        dmwarn.STATE.write_text("[]")
        self.assertIsNone(dmwarn.held(1.0, mv(10.0), 5.0))


class PlayTest(unittest.TestCase):
    def test_detached_and_silent(self) -> None:
        with mock.patch.object(dmwarn.subprocess, "Popen") as popen:
            PLAY()
        args, kw = popen.call_args
        self.assertEqual(args[0], ["paplay", str(dmwarn.SOUND)])
        self.assertTrue(kw["start_new_session"])
        self.assertEqual({kw[k] for k in ("stdin", "stdout", "stderr")}, {subprocess.DEVNULL})

    def test_no_player_no_error(self) -> None:
        with mock.patch.object(dmwarn.subprocess, "Popen", side_effect=OSError):
            PLAY()
