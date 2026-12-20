"""Where he looked and how fast he moved at the cue (review 1797609176): coach.tradecue, its rule as TradeDrill.Cue.cs."""
from __future__ import annotations

import unittest

from coach import tradecue as C
from coach import tradedrill as T
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "TradeDrill"


def rep(result: str, off: float | None = 5.0, speed: float | None = 2.0, stop: str | None = "still",
        shot_off: float | None = 3.0) -> dict:
    return {"result": result, "traded": result == "traded", "cue_speed": speed, "cue_off_deg": off, "limit": 78.2,
            "stop": stop, "stop_ms": None, "shot_off_deg": shot_off, "first_shot_s": None if shot_off is None else 0.6}


class CauseTest(unittest.TestCase):
    def test_off_angle_then_moving_then_aim(self) -> None:
        self.assertEqual(C.cause(rep("lost", off=85.0, speed=140.0)), "off_angle")
        self.assertEqual(C.cause(rep("missed_unseen", off=30.1, shot_off=None)), "off_angle")
        self.assertEqual(C.cause(rep("lost", off=30.0, speed=140.0)), "moving")
        self.assertEqual(C.cause(rep("missed_late", speed=3.0, stop="moving")), "moving")  # walked into the shot
        self.assertEqual(C.cause(rep("lost", speed=78.2)), "aim")
        self.assertEqual(C.cause(rep("missed_noshot", speed=None, stop=None, shot_off=None)), "aim")

    def test_kills_and_old_rows_have_none(self) -> None:
        for r in (rep("traded"), rep("traded_moving", speed=140.0), rep("knifed"), rep("lost", off=None), {"result": "lost"}):
            self.assertIsNone(C.cause(r))

    def test_score_splits_the_losses(self) -> None:
        g = T.score([rep("lost", off=85.0), rep("lost", speed=140.0), rep("missed_late", off=12.0), rep("missed_late"),
                     rep("traded"), {"result": "lost"}])
        self.assertEqual(g["losses"], {"off_angle": 1, "moving": 1, "aim": 2})
        self.assertEqual(T.score([])["losses"], {"off_angle": 0, "moving": 0, "aim": 0})


class ChecksTest(unittest.TestCase):
    def test_the_self_tests_check(self) -> None:
        good = [rep("traded"), rep("missed_unseen", shot_off=None), rep("lost", off=200.0, speed=0)]
        self.assertTrue(dict(C.checks(good))[C.LOGGED])
        self.assertFalse(dict(C.checks([]))[C.LOGGED])
        for bad in (rep("lost", speed=None), rep("lost", off=None), rep("lost", off=300.0), rep("lost", speed=-1.0),
                    rep("lost", off=True), rep("lost") | {"first_shot_s": None}, rep("lost", shot_off=None) | {"first_shot_s": 0.5}):
            self.assertFalse(dict(C.checks([rep("traded"), bad]))[C.LOGGED], bad)
        self.assertIn(C.LOGGED, dict(T.test_checks([])))
        self.assertIn("cue_off_deg", T.TEST_FIELDS)


class PluginTest(unittest.TestCase):
    def test_the_plugins_rule(self) -> None:
        cs = (PLUGIN / "TradeDrill.Cue.cs").read_text()
        self.assertIn(f"CueOffMax = {C.CUE_OFF_MAX:g}f;", cs)
        for field in ("cue_speed", "cue_off_deg", "shot_off_deg"):
            self.assertIn(f'["{field}"]', cs)
        self.assertIn('_cueOff > CueOffMax ? $"  looking {_cueOff:0}° away"', cs)
        self.assertIn('_cueSpeed > Limit(s) ? $"  moving at the cue: {_cueSpeed:0} u/s"', cs)
        self.assertIn('_d.Flash("TRADE!\\n" + CueNote(s, killer), 1.5f);', (PLUGIN / "TradeDrill.cs").read_text())
        stop = (PLUGIN / "TradeDrill.Stop.cs").read_text()
        self.assertIn("_shotOff = OffDeg(me, Killer());", stop)
        self.assertIn("row.Concat(CueRow())", stop)
        self.assertIn("ResetCue();", stop)


if __name__ == "__main__":
    unittest.main()
