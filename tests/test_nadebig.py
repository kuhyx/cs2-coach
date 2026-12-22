"""The lineups drill's one big sentence (coach/nadebig.py, plugins/NadeDrill/NadeDrill.Big.cs)."""
from __future__ import annotations

import unittest
from pathlib import Path

from coach import nadebig, nadeselfflash

PLUGIN = Path(__file__).resolve().parents[1] / "plugins" / "NadeDrill"


def row(n: object, **kw: object) -> dict:
    return {"label": "Closet Molotov", "how": "burst", "hud_lines": n, "technique": None, **kw}


class ChecksTest(unittest.TestCase):
    def ok(self, rows: list[dict]) -> bool:
        [(_, good)] = nadebig.checks(rows)
        return good

    def test_one_line(self) -> None:
        self.assertTrue(self.ok([row(0), row(1), row(1)]))
        self.assertFalse(self.ok([row(1), row(2)]))      # two lines once
        self.assertFalse(self.ok([row(0), row(0)]))      # never shown
        self.assertFalse(self.ok([row(1), row(None)]))   # a row without it
        self.assertFalse(self.ok([row(1), {k: v for k, v in row(1).items() if k != "technique"}]))
        self.assertFalse(self.ok([]))

    def test_run_from_the_self_flash_checks(self) -> None:
        names = [n for n, _ in nadeselfflash.checks([row(1)])]
        self.assertTrue(any(n.startswith("one sentence:") for n in names))


class PluginTest(unittest.TestCase):
    def test_one_sentence_big(self) -> None:
        main = (PLUGIN / "NadeDrill.cs").read_text()
        big = (PLUGIN / "NadeDrill.Big.cs").read_text()
        self.assertIn("BigHud = true, OneSentence = true", main)
        self.assertIn("StartFlash(s);", main)
        self.assertIn('BigResult(ResultText(how, landed, dist, "", bad), help,', main)
        self.assertIn('["hud_lines"] = HudLines()', main)
        self.assertNotIn("string HudBody()", main)
        self.assertIn("string HudBody()", big)
        self.assertIn('"In the air"', big)
        self.assertIn('$" {y:0}"', (PLUGIN / "SelfFlash.cs").read_text())   # "MISSED 292"
        self.assertNotIn("Footer(", (PLUGIN / "Wait.cs").read_text())
        self.assertNotIn("Score", (PLUGIN / "Idle.cs").read_text())
        self.assertIn('string DoneHud() => $"{(_timeUp ? "Time up" : "Done")}: {_tally!.Score}";', (PLUGIN / "Rush.cs").read_text())
        self.assertIn('"THIS is the picture: remember it"', (PLUGIN / "Picture.cs").read_text())
        self.assertNotIn("PrintToCenter", big)


if __name__ == "__main__":
    unittest.main()
