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


def threw(label: str, click: str | None, line: str | None, view: str = "blind") -> dict:
    return row(1, label=label, view=view, click=click, throw_line=line)


class LineTest(unittest.TestCase):
    """The sentence before a throw (review 1798458821)."""
    CLIMB = threw("Drum", "right", "A Short: JUMPTHROW")   # a jumpthrow thrown with the wrong click
    GOOD = [CLIMB, threw("Drum", "right", "JUMPTHROW, LEFT click"), threw("Xbox", "left", "CT Spawn: left click"),
            threw("Xbox", "left", "Smoke: CT Spawn", "call")]

    def ok(self, *rows: dict) -> list[bool]:
        return [good for _, good in nadebig.line_checks(list(rows))]

    def test_call_and_action_then_action_alone(self) -> None:
        self.assertEqual(self.ok(*self.GOOD), [True, True])
        self.assertEqual(self.ok(self.CLIMB, threw("Drum", None, "JUMPTHROW")), [True, True])   # he had not jumped

    def test_action_alone_only_after_a_slip(self) -> None:
        self.assertEqual(self.ok(self.CLIMB), [True, False])   # never seen
        self.assertEqual(self.ok(self.CLIMB, threw("Drum", "right", "RIGHT click")), [True, False])   # his click was right
        self.assertEqual(self.ok(self.CLIMB, threw("Xbox", "left", "LEFT click")), [True, False])   # another lineup
        self.assertEqual(self.ok(threw("Drum", "left", "LEFT click"), *self.GOOD), [True, False])   # the very first throw

    def test_no_brackets_and_never_empty(self) -> None:
        self.assertEqual(self.ok(*self.GOOD, threw("Xbox", "left", "Xbox (stand still): left click")), [False, True])
        self.assertEqual(self.ok(*self.GOOD, threw("Xbox", "left", None)), [False, False])
        self.assertEqual(self.ok(), [False, False])

    def test_with_the_self_tests_checks(self) -> None:
        self.assertEqual(len(nadebig.checks([row(1)], [row(1)])), 3)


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
        self.assertIn('f.Act : $"{ShortCall(s)}: {Action(s)}"', big)   # the short call and the action; after a slip the action
        self.assertIn("SpotLine(s)) +", big)   # the whole label on his console
        self.assertIn("Told(row, s);", (PLUGIN / "Bias.cs").read_text())


if __name__ == "__main__":
    unittest.main()
