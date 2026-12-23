"""The crosshair e2e's fight is certain, not luck (plugins/XhairReplay/XhairReplay.Fight.cs, 2026-12-23): until a rep
had one, the self-test's two released bots stand in each other's sight. The e2e's check is still a real hit or loss."""
from __future__ import annotations

import unittest
from pathlib import Path

from coach import xhairchecks

CHECK = "a fight followed (hits or a kill)"
PLUGIN = Path(__file__).resolve().parent.parent / "plugins" / "XhairReplay"


def src(name: str) -> str:
    return (PLUGIN / f"XhairReplay.{name}.cs").read_text()


class FightTest(unittest.TestCase):
    def test_only_a_hit_or_a_loss_is_a_fight(self) -> None:
        miss = {"result": "timeout_noshot", "hits": 0}
        for reps, ok in (([miss], False), ([miss, miss | {"result": "lost"}], True), ([miss, miss | {"hits": 1}], True)):
            self.assertIn((CHECK, ok), xhairchecks.test_checks(reps))

    def test_only_the_self_test_holds_their_feet_and_every_rep_end_lets_go(self) -> None:
        self.assertIn("if (!_d.Test || _testFought || _testStand || _phase != Phase.Fight || !sees) return;", src("Fight"))
        self.assertIn('_testFought |= _hits > 0 || result == "lost";', src("Fight"))
        judge = src("Judge")
        self.assertLess(judge.index("TestStand(me, bot, sees);"), judge.index("if (_phase != Phase.Hold) return;"))
        self.assertIn("TestFought(result);", judge)
        self.assertIn("TestWalk();", src("Safety").split("void RepOver()")[1])
        self.assertIn("TestWalk();", src("Draw").split("void Thaw()")[1])


if __name__ == "__main__":
    unittest.main()
