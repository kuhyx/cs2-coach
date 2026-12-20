"""The timings drill's one-sentence HUD (kuhy, 2026-12-20): coach.timingsbig and the plugin's Big.cs."""
from __future__ import annotations

import unittest

from coach import timingsbig as B
from coach import timingsdrill as T
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "TimingsDrill"


def run(**kw: object) -> dict:
    return {"result": "on pace", "ok": True, "secs": 4.1, "hud_lines": 1, "hud_result": "ON PACE 4.1s", **kw}


class RuleTest(unittest.TestCase):
    def test_a_row_shows_one_sentence_and_a_short_result(self) -> None:
        self.assertTrue(B.one_sentence(run()))
        self.assertTrue(B.one_sentence(run(result="slow", ok=False, hud_result="SLOW +1.2s")))
        self.assertTrue(B.one_sentence(run(result="timeout", ok=False, hud_result="TIME OUT")))
        for said in (B.AGAIN, B.AFK, "Session over: 3/5 on pace"):
            self.assertTrue(B.one_sentence(run(result="no_move", ok=False, hud_result=said)), said)
        self.assertFalse(B.one_sentence(run(hud_lines=2)))                                    # a second line on the screen
        self.assertFalse(B.one_sentence(run(hud_lines=0)))                                    # nothing shown in the run
        self.assertFalse(B.one_sentence(run(hud_result="4.10s · par 4.0s · ON PACE")))        # the old 3-part flash
        self.assertFalse(B.one_sentence(run(hud_result="ON PACE 4.1s\n4.10s, par 4.0s")))     # the detail stays on the console
        self.assertFalse(B.one_sentence(run(hud_result="SLOW +1.2s")))                        # not this result's sentence
        self.assertFalse(B.one_sentence(run(result="odd")))
        self.assertFalse(B.one_sentence({"result": "on pace", "ok": True, "hud_lines": 1}))   # an old plugin's row

    def test_the_self_tests_check(self) -> None:
        end = {"event": "complete", "runs": 2}
        self.assertEqual(B.checks([run(), end, run(result="slow", hud_result="SLOW +0.4s")]), [(B.CHECK, True)])
        self.assertEqual(B.checks([run(), run(hud_lines=3)]), [(B.CHECK, False)])
        self.assertEqual(B.checks([end]), [(B.CHECK, False)])
        self.assertEqual(B.checks([]), [(B.CHECK, False)])
        self.assertTrue(dict(T.test_checks([run()]))[B.CHECK])
        self.assertFalse(dict(T.test_checks([]))[B.CHECK])


class PluginTest(unittest.TestCase):
    def test_the_drill_runs_one_big_sentence(self) -> None:
        main = (PLUGIN / "TimingsDrill.cs").read_text()
        for s in ("BigHud = true,", "OneSentence = true,", "ScreenText.Clear()", "Told(row, Result(r, secs, result), PauseS);",
                  "ConsoleLine(r);", '_d.Console(Over(why) + " | " + _tally.Footer(_d.SecondsLeft()));'):
            self.assertIn(s, main)
        self.assertNotIn("string HudBody()", main)
        self.assertNotIn("_d.Flash(", main.replace('_d.Flash("GO", 1f)', ""))   # every result goes through Told
        big = (PLUGIN / "TimingsDrill.Big.cs").read_text()
        for s in ('$"Run to {Where(r)} in {', '$"Run to {Where(r)}"', '$"ON PACE {secs:0.0}s" + detail', '$"SLOW +{secs - r.ParS:0.0}s" + detail',
                  '"TIME OUT" + detail', 'row["hud_result"] = _d.Flash(text, s);', 'row["hud_lines"] = _d.ShownLines;', "_d.ResetShown();",
                  '$"Session over: {_tally!.OnPace}/{_tally.Runs} on pace"'):
            self.assertIn(s, big)
        self.assertIn(f'Again = "{B.AGAIN}", Afk = "{B.AFK}"', big)


if __name__ == "__main__":
    unittest.main()
