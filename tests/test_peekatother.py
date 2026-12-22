"""A first shot at the wrong enemy says so (coach/peekatother.py, plugins/PeekReplay/PeekReplay.AtOther.cs)."""
from __future__ import annotations

import unittest
from pathlib import Path

from coach import peekatother as A, peekbig, peekfirstoff

PLUGIN = Path(__file__).resolve().parents[1] / "plugins" / "PeekReplay"


def rep(hud: object, result: str = "lost", target: object = "other", off: object = 22.0) -> dict:
    return {"result": result, "first_target": target, "killer_off_deg": off, "hud_result": hud}


class ChecksTest(unittest.TestCase):
    def ok(self, reps: list[dict]) -> bool:
        [(name, good)] = A.checks(reps)
        self.assertEqual(name, A.CHECK)
        return good

    def test_his_under_a_rows(self) -> None:
        # review 1797867216, Under A vs Mid Doors: lost 22° and spray_miss 19.4° off the killer, then a won rep
        self.assertTrue(self.ok([rep("OTHER 22°"), rep("OTHER 19°", "spray_miss", off=19.4),
                                 rep("HEAD 1/2", "won", "killer", 0.4)]))
        self.assertEqual(A.word(19.5), "OTHER 20°")  # C# rounds a half away from zero
        self.assertTrue(A.at_other(rep(None)) and not A.at_other(rep(None, "won")) and not A.at_other(rep(None, target="killer")))

    def test_no_killer_shot_keeps_the_count(self) -> None:
        self.assertTrue(self.ok([rep("OTHER 0/2", off=None)]))
        self.assertFalse(self.ok([rep("OTHER 22°", off=None)]))

    def test_fails(self) -> None:
        self.assertFalse(self.ok([]))
        self.assertFalse(self.ok([rep("HIGH 317")]))                       # the killer-head offset kept
        self.assertFalse(self.ok([rep("BURST 0/2", "spray_miss", off=19.4)]))
        self.assertFalse(self.ok([rep("OTHER 21°")]))                      # the wrong degrees
        self.assertFalse(self.ok([rep(None)]))
        self.assertFalse(self.ok([rep("OTHER 5°", "won", "killer")]))      # degrees on a rep shot at the killer
        self.assertTrue(self.ok([rep("WRONG 0/2", "wrong_target"), rep("OTHER 1/2", "won")]))
        self.assertIn("OTHER", peekbig.WORDS)  # a one-word-one-number result (coach.peekbig)


class FirstAvgTest(unittest.TestCase):
    def test_a_bullet_at_the_other_enemy_is_not_in_the_mean(self) -> None:
        rows = [{"session": "s", "map": "m", "label": "Under A", "result": r, "first_target": t, "first_off": o}
                for r, t, o in (("lost", "other", [316.8, 299.9]), ("spray_miss", "other", [308.1, 376.4]),
                                ("won", "killer", [-5.5, -8.7]))]
        self.assertEqual(peekfirstoff.running(rows), [None, None, [-5.5, -8.7, 1]])


class PluginTest(unittest.TestCase):
    def test_wiring(self) -> None:
        at = (PLUGIN / "PeekReplay.AtOther.cs").read_text()
        self.assertIn('bool FirstAtOther => _firstTarget == "other";', at)
        self.assertIn('FirstAtOther && result is "lost" or SprayMiss', at)
        self.assertIn('$"OTHER {(_killerOffDeg is { } k ? $"{k:0}°" : _progress!.Heads)}"', at)
        self.assertIn("OtherTold(result) ?? AtOtherTold(result) ?? CheckTold(result)", (PLUGIN / "PeekReplay.Away.cs").read_text())
        self.assertIn("if (!counted && AtOther(result)) return AtOtherWord();", (PLUGIN / "PeekReplay.Big.cs").read_text())
        first = (PLUGIN / "PeekReplay.FirstOff.cs").read_text()
        self.assertIn('Str(r, "first_target") != "other"', first)
        self.assertIn("var mine = FirstAtOther ? null : _firstOff;", first)
        self.assertIn("mine != null ?", first)


if __name__ == "__main__":
    unittest.main()
