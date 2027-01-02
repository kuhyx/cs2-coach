"""The peek drill's one big sentence (coach/peekbig.py, plugins/PeekReplay/PeekReplay.Big.cs)."""
from __future__ import annotations

import unittest
from pathlib import Path

from coach import peekbig, peekrecent

PLUGIN = Path(__file__).resolve().parents[1] / "plugins" / "PeekReplay"


def rep(text: object, counted: bool = False, lines: object = 1) -> dict:
    return {"result": "won" if counted else "lost", "counted": counted, "hud_result": text, "hud_lines": lines}


class ChecksTest(unittest.TestCase):
    def ok(self, reps: list[dict]) -> bool:
        return peekbig.checks(reps)[0][1]

    def test_one_word_one_number(self) -> None:
        self.assertTrue(self.ok([rep("HEAD 2/2", True), rep("KILL 1/2", True), rep("SLOW 0.51"), rep("SLID 154"),
                                 rep("HIGH 5.0°"), rep("LEFT 12°"), rep("LOST 0/2"), rep("TIME 12")]))
        self.assertFalse(self.ok([rep("HEAD 1/2")]))           # HEAD on a rep that didn't count
        self.assertFalse(self.ok([rep("BODY 1/2", True)]))     # a counted win not read as one
        self.assertFalse(self.ok([rep("WON, head first", True)]))
        self.assertFalse(self.ok([rep("LOST")]))               # no number
        self.assertFalse(self.ok([rep("LOST 0/2\nSpot 1/3")]))
        self.assertFalse(self.ok([rep(None)]))
        self.assertFalse(self.ok([rep("LOST 0/2", lines=2)]))  # two lines once
        self.assertFalse(self.ok([rep("LOST 0/2", lines=0)]))
        self.assertFalse(self.ok([]))

    def test_run_from_the_self_test(self) -> None:
        names = [n for n, _ in peekrecent.checks([rep("LOST 0/2")])]
        self.assertIn(peekbig.CHECK, names)


class SideTest(unittest.TestCase):
    def ok(self, **row: object) -> bool:
        return peekbig.checks([row])[1][1]

    def test_side_word(self) -> None:
        self.assertEqual([peekbig.side_word(d) for d in (33.7, -10.7, 2.9, -3.0, None)],
                         ["Killer LEFT", "Killer RIGHT", "Two men", "Killer RIGHT", "Two men"])

    def test_said(self) -> None:
        self.assertTrue(self.ok())  # a one-bot rep
        self.assertTrue(self.ok(other=True, two_hud="Killer LEFT: 0/2", killer_side_deg=23.7, test_other=True))
        self.assertTrue(self.ok(other=True, two_hud="Two men: 1/2", killer_side_deg=None))
        self.assertTrue(self.ok(other=True, two_hud="STOP, then shoot", stop_check=True))
        self.assertTrue(self.ok(other=True, two_hud="AIM LOWER 3°", aim_hud="AIM LOWER 3°"))
        self.assertFalse(self.ok(other=True, two_hud="Killer RIGHT: 0/2", killer_side_deg=23.7))
        self.assertFalse(self.ok(other=True, two_hud="AK first: 0/2", killer_side_deg=23.7))
        self.assertFalse(self.ok(other=True, two_hud=3))
        self.assertFalse(self.ok(other=False, two_hud="Two men: 0/2"))
        self.assertFalse(self.ok(other=True, test_other=True))  # the staged rep said nothing
        self.assertFalse(peekbig.checks([])[1][1])


class PluginTest(unittest.TestCase):
    def test_one_sentence_big(self) -> None:
        main = (PLUGIN / "PeekReplay.cs").read_text()
        big = (PLUGIN / "PeekReplay.Big.cs").read_text()
        screen = (PLUGIN / "Screen.cs").read_text()
        self.assertIn("BigHud = true, OneSentence = true", main)
        self.assertIn("BigEnd(new Dictionary<string, object?>", main)
        self.assertNotIn("_d.Row(", main)
        self.assertIn('_d.Console($"Spot cleared: {s.Label}")', main)
        self.assertNotIn('"\\n', screen)                        # one line on the screen
        self.assertNotIn("Footer(", screen)
        self.assertIn('$"Stop, head: {_progress!.Heads}"', big)
        side = (PLUGIN / "PeekReplay.Side.cs").read_text()
        self.assertIn('$"{word}: {_progress!.Heads}"', side)      # a two-enemy spot: "Killer LEFT: 0/2"
        self.assertIn('(SwingRep ? FirstHud() : null) ?? SwingHud()', big)  # before a swing rep's sentence
        self.assertIn(f"const double SameDeg = {peekbig.SAME_DEG:g};", side)
        self.assertIn('row["hud_result"] = _d.Flash(BigWord(', big)
        self.assertIn('row["hud_lines"] = _d.ShownLines;', big)
        for w in peekbig.WORDS:
            self.assertTrue(f'"{w}"' in big or f'$"{w} ' in (PLUGIN / "PeekReplay.AtOther.cs").read_text(), w)
        self.assertIn("DoneConsole();", (PLUGIN / "PeekReplay.End.cs").read_text())
        self.assertNotIn("IdleHud", (PLUGIN / "PeekReplay.Safety.cs").read_text())
        self.assertIn('"SWING: tap, then click"', (PLUGIN / "PeekReplay.Swing.cs").read_text())


if __name__ == "__main__":
    unittest.main()
