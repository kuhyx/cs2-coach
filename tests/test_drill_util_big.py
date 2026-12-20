"""The utility drill's one-sentence HUD (kuhy, 2026-12-20): coach.utilbig and the plugin's Big.cs."""
from __future__ import annotations

import unittest

from coach import utilbig as B
from coach import utildrill as U
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "UtilityDrill"


def throw(**kw: object) -> dict:
    return {"useful": True, "hud_lines": 1, "hud_result": "USEFUL 2.4 s", "hud_cue": "FIRST THROW COUNTS", **kw}


class RuleTest(unittest.TestCase):
    def test_a_row_shows_one_sentence_and_short_lines(self) -> None:
        self.assertTrue(B.one_sentence(throw()))
        for said in ("WASTED 12 HP", "WASTED 0.8 s", "SELF-FLASHED 1.1 s", "SELF-FLASHED 3 s", "NO BURST", "USEFUL 30 HP"):
            self.assertTrue(B.one_sentence(throw(hud_result=said)), said)
        for cue in ("REPEAT: blue ring, blue dot, same jump", "REPEAT: blue ring, blue dot, still", "AGAIN: green = your match",
                    "ONCE MORE: behind your match", "LAP 2"):
            self.assertTrue(B.one_sentence(throw(hud_cue=cue)), cue)
        self.assertFalse(B.one_sentence(throw(hud_lines=2)))                                   # a second line on the screen
        self.assertFalse(B.one_sentence(throw(hud_lines=0)))                                   # nothing shown in the throw
        self.assertFalse(B.one_sentence(throw(hud_result="WASTED 0.8 s · 340 u short-left")))  # the old two-part flash
        self.assertFalse(B.one_sentence(throw(hud_result="WASTED 0.8 s\n340 u short-left")))   # the reason stays on the console
        self.assertFalse(B.one_sentence(throw(hud_cue="BOTS REACT · FIRST THROW COUNTS")))     # bots react: the console
        self.assertFalse(B.one_sentence(throw(hud_cue="")))                                    # no start flash
        self.assertFalse(B.one_sentence({"useful": True, "hud_lines": 1}))                     # an old plugin's row

    def test_the_self_tests_check(self) -> None:
        self.assertEqual(B.checks([throw(), throw(useful=False, hud_result="NO BURST")]), [(B.CHECK, True)])
        self.assertEqual(B.checks([throw(), throw(hud_lines=3)]), [(B.CHECK, False)])
        self.assertEqual(B.checks([]), [(B.CHECK, False)])
        self.assertFalse(dict(U.test_checks([throw(nade="flashbang", hit=2.0) | {"hud_lines": 2}]))[B.CHECK])
        self.assertFalse(dict(U.test_checks([{"event": "complete"}]))[B.CHECK])


class PluginTest(unittest.TestCase):
    def test_the_drill_runs_one_big_sentence(self) -> None:
        main = (PLUGIN / "UtilityDrill.cs").read_text()
        for s in ("BigHud = true,", "OneSentence = true,", "ScreenText.Clear()", "_cue = _d.Flash(Cue(_tally), 2.5f);",
                  "ConsoleLine(s);", "_d.Row(Told(new Dictionary<string, object?>", "}, Result(s, how, miss)));"):
            self.assertIn(s, main)
        self.assertNotIn("string HudBody()", main)
        self.assertEqual(main.count("_d.Flash("), 1)   # the start cue; every result goes through Told
        for f in ("UtilityDrill.cs", "UtilityDrill.Show.cs", "UtilityDrill.Hud.cs", "UtilityDrill.Big.cs"):
            self.assertNotIn("PrintToChat", (PLUGIN / f).read_text(), f)
        hud = (PLUGIN / "UtilityDrill.Hud.cs").read_text()
        self.assertNotIn("HudBody", hud)
        self.assertNotIn("BOTS REACT", hud)
        self.assertIn('"\\nbots react: they turn from a flash they see"', hud)
        big = (PLUGIN / "UtilityDrill.Big.cs").read_text()
        for s in ('"DONE: " + _tally.Score', '$"{s.Goal}: {s.Label}"', '"In the air..."', '$"Burning {_fx.Hit:0} HP"',
                  'row["hud_result"] = _d.Flash(text, PauseS);', 'row["hud_cue"] = _cue;', 'row["hud_lines"] = _d.ShownLines;',
                  "_d.ResetShown();", '"\\n" + w', '"\\nwasted: look away as it pops"'):
            self.assertIn(s, big)
        self.assertIn('_d.Console("green: where your match one burst', (PLUGIN / "UtilityDrill.Show.cs").read_text())


if __name__ == "__main__":
    unittest.main()
