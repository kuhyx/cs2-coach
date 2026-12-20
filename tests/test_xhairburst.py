"""A held spray at long range fails the xhair rep (idea 1797606364-4): coach.xhairburst and its
mirror of plugins/XhairReplay/Burst.cs."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

from coach import xhairburst as B
from coach import xhairchecks, xhairscore

CS = (Path(__file__).resolve().parent.parent / "plugins" / "XhairReplay" / "Burst.cs").read_text()


def rep(result: str = "lost", n: int = 1, u: float | None = 900, weapon: str = "weapon_ak47", **kw) -> dict:
    return {"result": result, "won": result == "won", "burst_max": n, "burst_u": u, "weapon": weapon, "shots": max(n, 1)} | kw


class BurstRule(unittest.TestCase):
    def test_limits_and_the_plugin_agree(self) -> None:
        self.assertEqual((B.limit("weapon_ak47"), B.limit("weapon_usp_silencer"), B.limit(None)), (800.0, 700.0, 800.0))
        pistols = set(re.findall(r'"(weapon_\w+)"', CS))
        self.assertEqual(pistols, B.PISTOLS)
        for name, val in (("GapS", B.GAP_S), ("Shots", B.BURST_SHOTS), ("RifleU", B.RIFLE_U), ("PistolU", B.PISTOL_U)):
            self.assertEqual(float(re.search(rf"{name} = ([\d.]+)f?", CS).group(1)), val, name)
        self.assertIn(f'Note = "{B.NOTE}"', CS)

    def test_expected(self) -> None:
        self.assertTrue(B.expected(rep(n=4, u=1300)))
        self.assertFalse(B.expected(rep(n=4, u=800)))       # at the limit, not past it
        self.assertTrue(B.expected(rep(n=4, u=910)))        # spot 25 of review 1797771641
        self.assertFalse(B.expected(rep(n=3, u=2000)))      # a burst of 3 is a tap
        self.assertTrue(B.expected(rep(n=4, u=800, weapon="weapon_usp_silencer")))
        self.assertFalse(B.expected(rep(n=8, u=None)))
        self.assertFalse(B.expected(rep(n=0, u=None)))
        self.assertIsNone(B.expected({"result": "won"}))
        self.assertIsNone(B.expected({"burst_max": True}))

    def test_a_sprayed_rep_is_a_loss(self) -> None:
        rs = [rep("sprayed", 4, 1500, shots=4), rep("won", 2, 1500, first_head=True, hits=1)]
        s = xhairscore.spots([{"spot": 1, "label": "A", **r} for r in rs])
        self.assertEqual((s["1"]["won"], s["1"]["reps"]), (1, 2))
        self.assertFalse(xhairscore.won(rs[0]))
        self.assertEqual(xhairscore.score(rs)["fails"], {"sprayed": 1})

    def test_checks(self) -> None:
        good = [rep("sprayed", 4, 1500, shots=6), rep("lost", 2), rep("won", 3, 3000, won=True),
                rep("lost", 5, 600), {"event": "complete"}]
        self.assertTrue(B.sprayed_ok(good))
        bad = ([], [rep("lost", 4, 1500)], [rep("sprayed", 2, 1500)], [rep("sprayed", 4, 1500, won=True)],
               [rep("sprayed", 4, 1500, shots=3)], [{"result": "lost"}])
        for b in bad:
            self.assertFalse(B.sprayed_ok(b), b)
        self.assertIn(B.checks(good)[0], [c for c in xhairchecks.test_checks(good) if c[0] == B.checks(good)[0][0]])


if __name__ == "__main__":
    unittest.main()
