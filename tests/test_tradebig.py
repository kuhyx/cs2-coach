"""The trade drill's one-sentence HUD (review 1797711430): coach.tradebig and the plugin's Big.cs, Sentence.cs."""
from __future__ import annotations

import unittest

from coach import tradeaim as A
from coach import tradebig as B
from coach import tradedrill as T
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "TradeDrill"
CORE = ROOT / "plugins" / "DrillCore"


def rep(**kw: object) -> dict:
    return {"result": "traded", "hud_lines": 1, "hud_cue": "TRADE!", "hud_cue_ms": 0, "aim": None, "look": None, "said": "TRADED 2.7", **kw}


class RuleTest(unittest.TestCase):
    def test_a_row_shows_one_sentence_and_the_cue_alone(self) -> None:
        self.assertTrue(B.one_sentence(rep()))
        self.assertFalse(B.one_sentence(rep(hud_lines=2)))                     # a second line on the screen
        self.assertFalse(B.one_sentence(rep(hud_lines=0)))                     # nothing shown in the whole rep
        self.assertFalse(B.one_sentence(rep(hud_cue="TRADE!  looking 85° away")))  # the note stays on the console
        self.assertFalse(B.one_sentence({"result": "traded"}))                 # an old plugin's row

    def test_the_cue_is_on_the_screen_on_its_tick(self) -> None:
        self.assertTrue(B.on_the_tick(rep()))
        self.assertTrue(B.on_the_tick(rep(hud_cue_ms=49)))
        self.assertFalse(B.on_the_tick(rep(hud_cue_ms=50)))
        self.assertFalse(B.on_the_tick(rep(hud_cue_ms=484)))                   # the HUD's 0.5 s timer
        self.assertFalse(B.on_the_tick(rep(hud_cue_ms=None)))                  # replaced before it was drawn
        self.assertFalse(B.on_the_tick({"result": "traded"}))                  # an old plugin's row

    def test_a_result_is_one_word_and_one_number(self) -> None:
        for said in ("TRADED 2.7", "Slow 2.6", "NO SHOT 1.0", "UNSEEN 5.0", "LATE 5.6", "LEFT 55", "Again 0.46"):
            self.assertTrue(B.in_words(rep(said=said)), said)
        self.assertFalse(B.in_words(rep(said="TRADED")))
        self.assertFalse(B.in_words(rep(result="missed_noshot", said="Too slow: saw him, no shot")))
        self.assertFalse(B.in_words({"event": "late_kill", "late_s": 0.6}))
        self.assertTrue(B.in_words({"event": "late_kill", "said": "LATE 5.6"}))
        self.assertTrue(B.in_words(rep(result="lost", said=None)))
        late = {"event": "late_kill", "said": "LATE by 0.6 s: not a trade"}
        self.assertIn((B.WORD_CHECK, False), B.checks([rep(), late]))

    def test_the_self_tests_check(self) -> None:
        good = [(B.CHECK, True), (B.TICK_CHECK, True), (B.WORD_CHECK, True), (A.CHECK, True), (A.LOOKED, False)]
        self.assertEqual(B.checks([rep(), rep(result="lost")]), good)
        self.assertEqual(B.checks([rep(), rep(hud_lines=3)])[0], (B.CHECK, False))
        self.assertEqual(B.checks([rep(), rep(hud_cue_ms=300)])[1], (B.TICK_CHECK, False))
        self.assertEqual(B.checks([]), [(B.CHECK, False), (B.TICK_CHECK, False), (B.WORD_CHECK, False), (A.CHECK, False), (A.LOOKED, False)])
        self.assertEqual(dict(T.test_checks([rep()]))[B.CHECK], True)
        self.assertEqual(dict(T.test_checks([rep()]))[B.TICK_CHECK], True)
        self.assertIn(B.CHECK, dict(T.test_checks([])))


class PluginTest(unittest.TestCase):
    def test_the_drill_runs_one_big_sentence(self) -> None:
        main = (PLUGIN / "TradeDrill.cs").read_text()
        for s in ("BigHud = true,", "OneSentence = true,", "ScreenText.Clear()", '_hudCue = _d.Flash("TRADE!\\n" + CueNote(s, killer), 1.5f);',
                  ".Concat(BigRow())", "ConsoleLine(s);"):
            self.assertIn(s, main)
        self.assertNotIn("string HudBody()", main)
        big = (PLUGIN / "TradeDrill.Big.cs").read_text()
        for s in ('"Walk to the green ring"', '"Your mate is about to go down"', '"Ready: move to start"', '["hud_cue"] = _hudCue, ["hud_lines"] = _d.ShownLines',
                  "_d.ResetShown();"):
            self.assertIn(s, big)
        self.assertEqual(B.CUE, "TRADE!")

    def test_the_lines_moved_to_the_console(self) -> None:
        self.assertIn("_d.Console(Hud(s));", (PLUGIN / "TradeDrill.Hint.cs").read_text())
        lap = (PLUGIN / "Model.Lap.cs").read_text()
        self.assertIn('$"LAP {Lap}: " + (weak.Length > 0 ? $"your {next.Length} weak spots" : held ? "every spot but the clean ones" : "every spot again")', lap)
        self.assertIn('"TRADED, but moving\\n(', (PLUGIN / "TradeDrill.Stop.cs").read_text())
        self.assertIn('"VOID: not your kill, again\\n', (PLUGIN / "TradeDrill.Void.cs").read_text())

    def test_drillcore_splits_a_flash_into_the_sentence_and_the_rest(self) -> None:
        sentence = (CORE / "Sentence.cs").read_text()
        for s in ("public bool OneSentence { get; init; }", "public static string First(string text)", "foreach (var l in Sentence.Rest(text)) Console(l);",
                  "if (Me() is { IsBot: false } me) me.PrintToConsole(line);", "ShownLines = Math.Max(ShownLines, Sentence.Count(body))"):
            self.assertIn(s, sentence)
        hud = (CORE / "Hud.cs").read_text()
        self.assertIn("if (OneSentence) text = Said(text);", hud)
        self.assertIn('WithChat(OneSentence && flash != "" ? "" : Own(HudBody()), flash)', hud)
        self.assertIn("Shown(body);", hud)

    def test_a_flash_and_a_new_phase_are_drawn_without_the_timer(self) -> None:
        hud = (CORE / "Hud.cs").read_text()
        flash = hud[hud.index("public string Flash("):hud.index("public float? ShownAt(")]
        self.assertLess(flash.index("_flashAt = Server.CurrentTime;"), flash.index("Draw();"))  # a chat line loses to it
        self.assertNotIn("Keep();", flash)
        self.assertIn("if (HudPhase != null) _p.RegisterListener<Listeners.OnTick>(DrawOnPhase);", (CORE / "Drill.cs").read_text())
        self.assertIn("HudPhase = () => (int)_phase,", (PLUGIN / "TradeDrill.cs").read_text())
        self.assertIn('row["hud_cue_ms"] = _hudCue != null', (PLUGIN / "TradeDrill.Big.cs").read_text())


if __name__ == "__main__":
    unittest.main()
