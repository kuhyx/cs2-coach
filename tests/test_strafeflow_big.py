"""One big sentence on the flow HUD (review 1797861550; coach/strafeflowbig.py, StrafeFlow.Big.cs)."""
from __future__ import annotations

import unittest
from pathlib import Path

from coach import strafeflowbig as B
from tests.test_strafeflow import played

PLUGIN = Path(__file__).resolve().parents[1] / "plugins" / "StrafeFlow"


def own(result: str, **kw: object) -> dict:
    return {"pace": "self", "result": result, "stop": 13, **kw}


class WordsTest(unittest.TestCase):
    def test_one_word_and_one_number(self) -> None:
        self.assertEqual(B.words(own("clean", streak=3, gap_ms=0)), "STREAK 3")
        self.assertEqual(B.words(own("late_tap", gap_ms=62, stop_ms=62)), "LATE 62")
        self.assertEqual(B.words(own("slow", gap_ms=10, stop_ms=210)), "SLOW 210")
        self.assertEqual(B.words(own("let_go", gap_ms=None, release_ms=240)), "LET GO 240")
        self.assertEqual(B.words(own("let_go", gap_ms=None, release_ms=None)), "LET GO")
        self.assertEqual(B.words(own("late", stop_ms=None)), "NO STOP")
        self.assertEqual(B.words(own("overshoot", gap_ms=20)), "OVERSHOOT 20")

    def test_colors(self) -> None:
        self.assertEqual([B.color(own("late_tap", gap_ms=g)) for g in (32, 33, 80, 81, None)],
                         [B.LIME, B.YELLOW, B.YELLOW, B.RED, B.RED])
        cue = {"result": "slow", "stop": 1}
        self.assertEqual(B.color({**cue, "result": "clean", "decel_ms": 16}), B.LIME)
        self.assertEqual(B.color({**cue, "decel_ms": 200}), B.YELLOW)
        self.assertEqual(B.color({**cue, "decel_ms": None, "stop_ms": 300}), B.RED)
        self.assertEqual(B.color({**cue, "result": "let_go", "decel_ms": 100}), B.RED)
        self.assertEqual(B.color({**cue, "result": "late", "stop_ms": None}), B.RED)


class ChecksTest(unittest.TestCase):
    def failed(self, rs: list[dict]) -> list[str]:
        return [name for name, ok in B.test_checks(rs) if not ok]

    def test_the_self_test(self) -> None:
        good = played()
        self.assertEqual(self.failed(good), [])
        lines, colored, said, leads = (name for name, _ in B.test_checks(good))
        self.assertEqual(self.failed([{**r, "hud_lines": 2} if r.get("stop") == 3 else r for r in good]), [lines])
        self.assertEqual(self.failed([{**r, "hud_lines": 0} for r in good]), [lines])
        self.assertEqual(self.failed([{**r, "hud_color": "#ffffff"} if r.get("stop") == 3 else r for r in good]), [colored])
        self.assertEqual(self.failed([{**r, "said": "CLEAN · gap 0 ms ✓79"} if r.get("pace") == "self" else r for r in good]),
                         [said])
        for led in (None, [20.0, 0.6]):  # never read, never ran
            self.assertEqual(self.failed([{**r, "hud_lead": led} for r in good]), [leads])
        for led in ([215.0, 0.0], [215.0, -6.45]):  # left at the eye, put behind it
            self.assertEqual(self.failed([*good, {**good[-1], "hud_lead": led}]), [leads])
        self.assertEqual(self.failed([]), [lines, colored, said, leads])


class PluginTest(unittest.TestCase):
    def test_one_sentence_big(self) -> None:
        main = (PLUGIN / "StrafeFlow.cs").read_text()
        big = (PLUGIN / "StrafeFlow.Big.cs").read_text()
        self.assertIn("BigHud = true, OneSentence = true", main)
        text = (PLUGIN.parent / "DrillCore" / "ScreenText.cs").read_text()
        self.assertIn(f"const float Lead = {B.LEAD_S:.3f}f;", text)
        self.assertIn('"Press, then lift."', big)
        self.assertIn('$"Clean {_n.Clean}"', big)
        self.assertNotIn("PrintToCenter", (PLUGIN / "StrafeFlow.Cues.cs").read_text())
        self.assertFalse(any("Marks.Text" in p.read_text() for p in PLUGIN.glob("*.cs")))


if __name__ == "__main__":
    unittest.main()
