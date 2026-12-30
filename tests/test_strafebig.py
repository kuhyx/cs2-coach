"""The strafe drill's one-sentence HUD (kuhy, 2026-12-20): coach.strafebig and the plugin's Big.cs."""
from __future__ import annotations

import unittest

from coach import strafebig as B
from coach import strafeseed
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "StrafeDrill"


def rep(**kw: object) -> dict:
    return {"result": "won", "hud_lines": 1, "hud_result": "COUNTER 85 ms", **kw}


class RuleTest(unittest.TestCase):
    def test_a_row_shows_one_sentence_and_a_short_result(self) -> None:
        for shown in ("COUNTER 85 ms", "COUNTER", "MOVING +12 u/s", "MOVING", "RELEASED", "STILL", "PARKED", "NO SHOT", "FINISH 44"):
            self.assertTrue(B.one_sentence(rep(hud_result=shown)), shown)
        self.assertFalse(B.one_sentence(rep(hud_lines=2)))                          # a second line on the screen
        self.assertFalse(B.one_sentence(rep(hud_lines=0)))                          # nothing shown in the whole rep
        self.assertFalse(B.one_sentence(rep(hud_result="MOVING +12 u/s\n40 ms early")))  # the detail stays on the console
        self.assertFalse(B.one_sentence(rep(hud_result="FAILED: MOVING")))
        self.assertFalse(B.one_sentence(rep(hud_result=None)))
        self.assertFalse(B.one_sentence({"result": "won"}))                        # an old plugin's row

    def test_the_self_tests_check(self) -> None:
        self.assertEqual(B.checks([rep(), rep(result="moving", hud_result="MOVING +3 u/s")]), [(B.CHECK, True)])
        self.assertEqual(B.checks([rep(), rep(hud_lines=3)]), [(B.CHECK, False)])
        self.assertEqual(B.checks([]), [(B.CHECK, False)])
        self.assertTrue(dict(strafeseed.test_checks([rep()]))[B.CHECK])
        self.assertIn(B.CHECK, dict(strafeseed.test_checks([])))


class PluginTest(unittest.TestCase):
    def test_the_drill_runs_one_big_sentence(self) -> None:
        main = (PLUGIN / "StrafeDrill.cs").read_text()
        for s in ("BigHud = true,", "OneSentence = true,", "ScreenText.Clear()", '_d.Flash(TitleCard(), 4f);',
                  "_d.Console(_tally.Footer(0));"):
            self.assertIn(s, main)
        self.assertNotIn("string HudBody()", main)
        big = (PLUGIN / "StrafeDrill.Big.cs").read_text()
        for s in ('GoalDone() ?? (', '"Session over" : $"Session over: {_tally.CounterPct} counter-strafed")', '_phase is Phase.Live or Phase.Fight ? "" : Task',
                  "var shown = _d.Flash(FinishHud(result) ?? SprayHud(result) ?? ReleasedHud(moving) ?? Result(result, moving), PauseS);", '["hud_result"] = shown, ["hud_lines"] = _d.ShownLines',
                  "_d.ResetShown();", "| {_tally.Footer(_d.SecondsLeft())}"):
            self.assertIn(s, big)
        judge = (PLUGIN / "StrafeDrill.Judge.cs").read_text()
        self.assertIn(".Concat(BigRow(result, moving))", judge)
        self.assertIn("ConsoleLine(s, result);", judge)
        self.assertNotIn("_result", judge)

    def test_every_flash_is_one_short_sentence(self) -> None:
        texts = {"StrafeDrill.Forward.cs": '_d.Flash("PART 3: walk W at him, tap S to stop, then shoot", 4f);',
                 "StrafeDrill.Seed.cs": '_d.Flash($"{s.Label} skipped: no place for him", PauseS);',
                 "StrafeDrill.Away.cs": 'AwayHud() => $"PAUSED: {(_fwd ? "walk W" : "strafe A-D")} to go on";'}
        for f, s in texts.items():
            self.assertIn(s, (PLUGIN / f).read_text(), f)
        self.assertIn('_d.Console($"paused ({_awayWhy}): {DrillKit.Clock(_awayLeft)} left', (PLUGIN / "StrafeDrill.Away.cs").read_text())
        for f in PLUGIN.glob("*.cs"):
            for line in f.read_text().splitlines():
                if "_d.Flash(" in line:
                    self.assertNotIn("\\n", line.split("_d.Flash(", 1)[1], f.name)  # no second line in a flash


if __name__ == "__main__":
    unittest.main()
