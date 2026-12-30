"""coach.strafestill (idea 1797862536-3): a still stop shows the wait from his tap to the shot, "STILL 690 ms"."""
from __future__ import annotations

import unittest

from coach import strafebig, strafeseed, strafestill
from coach.paths import ROOT

SRC = (ROOT / "plugins/StrafeDrill/StrafeDrill.Still.cs").read_text()
JUDGE = (ROOT / "plugins/StrafeDrill/StrafeDrill.Judge.cs").read_text()


def row(hud: str, tap: float | None = None, stop: str = "still", moving: bool | None = False) -> dict:
    return {"result": "won", "stop": stop, "moving": moving, "tap_ms": tap, "real_tap": tap is not None, "hud_result": hud, "hud_lines": 1}


class StillTest(unittest.TestCase):
    def test_shown(self) -> None:
        self.assertEqual(strafestill.shown(row("", 690.0)), "STILL 690 ms")
        self.assertEqual(strafestill.shown(row("", 1220)), "STILL 1220 ms")
        self.assertEqual(strafestill.shown(row("")), "STILL")
        turn = row("", 1330) | {"up_ms": 643}  # review 1798650060: his last tap was a change of direction
        self.assertEqual(strafestill.shown(turn | {"real_tap": False}), "RELEASED 643 ms")
        self.assertEqual(strafestill.shown(turn | {"real_tap": None}), "STILL")  # can't tell

    def test_checks(self) -> None:
        ok = [row("STILL 690 ms", 690.0), row("STILL"), row("MOVING", 300.0, moving=True), row("COUNTER 80 ms", 80.0, "counter")]
        self.assertEqual(strafestill.checks(ok), [(strafestill.CHECK, True)])
        self.assertTrue(strafestill.checks([{**row("FINISH 40", 690.0), "result": "unfinished"}])[0][1])
        self.assertTrue(strafestill.checks([{**row("SPRAYED 5", 690.0), "result": "sprayed"}])[0][1])
        self.assertFalse(strafestill.checks([row("STILL", 690.0)])[0][1])
        self.assertFalse(strafestill.checks([row("STILL 690 ms")])[0][1])
        self.assertIn((strafestill.CHECK, False), strafeseed.test_checks([row("STILL", 359.0)]))

    def test_one_sentence(self) -> None:
        self.assertTrue(strafebig.one_sentence(row("STILL 1220 ms", 1220.0)))

    def test_plugin(self) -> None:
        self.assertIn('_realTap == true && _tapMs is { } t ? $"STILL {t:0} ms" : "STILL"', SRC)
        self.assertIn('_ => StillText() }', JUDGE)


if __name__ == "__main__":
    unittest.main()
