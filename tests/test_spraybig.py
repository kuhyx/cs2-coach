"""The spray drill's one-sentence HUD (kuhy, 2026-12-20): coach.spraybig and the plugin's SprayDrill.Big.cs."""
from __future__ import annotations

import unittest

from coach import spraybig as B
from coach import spraydrill as S
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "SprayDrill"


def rep(**kw: object) -> dict:
    return {"result": "spray", "hud_lines": 1, "hud_said": "First 10: 7/10 on him", **kw}


class RuleTest(unittest.TestCase):
    def test_a_row_shows_one_sentence(self) -> None:
        self.assertTrue(B.one_sentence(rep()))
        self.assertTrue(B.one_sentence(rep(result="released", hud_said="RELEASED at 14/30")))
        self.assertFalse(B.one_sentence(rep(hud_lines=2)))                       # a second line on the screen
        self.assertFalse(B.one_sentence(rep(hud_lines=0)))                       # nothing shown in the whole spray
        self.assertFalse(B.one_sentence(rep(hud_said="First 10: 7/10 on him\nall 30: 21")))  # the rest is the console's
        self.assertFalse(B.one_sentence(rep(hud_said="")))
        self.assertFalse(B.one_sentence(rep(hud_said=None)))
        self.assertFalse(B.one_sentence({"result": "spray"}))                    # an old plugin's row

    def test_the_self_tests_check(self) -> None:
        events = [{"event": "carried", "sprays": 1}, {"event": "blocked", "spot": 2}, {"event": "complete"}]
        self.assertEqual(B.checks([rep(), rep(result="moved", hud_said="TOO CLOSE: stay behind the red line"), *events]),
                         [(B.CHECK, True)])
        self.assertEqual(B.checks([rep(), rep(hud_lines=3)]), [(B.CHECK, False)])
        self.assertEqual(B.checks(events), [(B.CHECK, False)])                  # no spray at all
        self.assertEqual(B.checks([]), [(B.CHECK, False)])
        self.assertTrue(dict(S.test_checks([rep()]))[B.CHECK])
        self.assertFalse(dict(S.test_checks([rep(hud_lines=2)]))[B.CHECK])
        self.assertIn("hud_lines", S.TEST_SHOW)


class PluginTest(unittest.TestCase):
    def test_the_drill_runs_one_big_sentence(self) -> None:
        main = (PLUGIN / "SprayDrill.cs").read_text()
        for s in ("BigHud = true,", "OneSentence = true,", "ScreenText.Clear()", "BigRow(row, said);", "ConsoleLine(s);",
                  "var said = _d.Flash(ResultText(", "_d.Console(_tally.Footer(0));"):
            self.assertIn(s, main)
        self.assertLess(main.index("BigRow(row, said);"), main.index("_d.Row(row);"))  # the row carries the fields
        self.assertNotIn("string HudBody()", main)
        self.assertNotIn("string HudBody()", (PLUGIN / "SprayDrill.Close.cs").read_text())
        big = (PLUGIN / "SprayDrill.Big.cs").read_text()
        for s in ('Instruction = "Spray the whole magazine in one hold"', '"TOO CLOSE: back up behind the red line"',
                  '"Let go, then spray"', '"Spray drill: starting"', '$"Session over: {_tally.Sprays} sprays"',
                  '$"First 10: {first10}/10 on him{all}', '$"PERFECT: {_mag}/{_mag}{all}', '$"RELEASED at {n}/{_mag}\\n',
                  '$"PARTIAL: {n} bullets, reload first\\n', '$"TOO CLOSE: stay behind the red line\\n',
                  'row["hud_said"] = said;', 'row["hud_lines"] = _d.ShownLines;', "_d.ResetShown();"):
            self.assertIn(s, big)

    def test_the_other_flashes_lead_with_one_sentence(self) -> None:
        sight = (PLUGIN / "SprayDrill.Sight.cs").read_text()
        self.assertIn('$"Spot {tally.Current + 1} skipped: no line of sight\\n', sight)
        self.assertIn('$"BLOCKED: {shortN}/{n} stopped short\\n', sight)

    def test_every_file_fits(self) -> None:
        for f in ("SprayDrill.cs", "SprayDrill.Big.cs", "SprayDrill.Close.cs", "SprayDrill.Sight.cs"):
            self.assertLessEqual(len((PLUGIN / f).read_bytes()), 15000, f)
        self.assertLessEqual(len((ROOT / "coach" / "spraydrill.py").read_bytes()), 15000)


if __name__ == "__main__":
    unittest.main()
