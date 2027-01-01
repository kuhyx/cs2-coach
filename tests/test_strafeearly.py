"""A click during the stop says EARLY and the ms: coach.strafeearly and the plugin's Judge.cs."""
from __future__ import annotations

import unittest

from coach import strafebig, strafeearly as E, strafeseed
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "StrafeDrill"


def rep(said: str, early: float | None = None, **kw: object) -> dict:
    return {"result": "moving", "hud_result": said, "early_ms": early, "hud_lines": 1, **kw}


class CheckTest(unittest.TestCase):
    def test_early_ms_picks_the_word(self) -> None:
        early, moving = rep("EARLY 30 ms", 30.0), rep("MOVING +12 u/s")
        self.assertEqual(E.checks([early, moving, rep("COUNTER 85 ms", result="won")]), [(E.CHECK, True)])
        self.assertFalse(E.checks([early, rep("MOVING +12 u/s", 40.0)])[0][1])  # stopping, yet told MOVING
        self.assertFalse(E.checks([rep("EARLY 30 ms", 31.0)])[0][1])            # another number
        self.assertFalse(E.checks([early, rep("EARLY 30 ms")])[0][1])           # not stopping
        self.assertFalse(E.checks([moving])[0][1])                              # no early shot in the self-test
        self.assertTrue(strafebig.one_sentence(early))

    def test_the_self_test_checks_and_shows_it(self) -> None:
        self.assertIn(E.CHECK, dict(strafeseed.test_checks([])))
        self.assertIn("early_ms", strafeseed.TEST_SHOW)


class PluginTest(unittest.TestCase):
    def test_the_sentence_and_its_staged_shot(self) -> None:
        judge = (PLUGIN / "StrafeDrill.Judge.cs").read_text()
        self.assertIn('moving == true ? (_earlyMs is { } e ? $"EARLY {e:0} ms" : _over is { } o', judge)
        self.assertIn("if (TestEarly(me, s, now)) return;", (PLUGIN / "StrafeDrill.TestBlock.cs").read_text())


if __name__ == "__main__":
    unittest.main()
