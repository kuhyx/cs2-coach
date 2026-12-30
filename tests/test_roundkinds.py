"""coach.roundkinds: the questions each kind of flagged death asks."""
from __future__ import annotations

import unittest

from coach import roundkinds as K


def ask(flag: dict, f: dict | None = None, facts: dict | None = None) -> list[dict]:
    qs: list[dict] = []
    K.ask(flag, f, facts or {}, qs, 2)
    return qs


class AskTest(unittest.TestCase):
    def test_positioning(self) -> None:
        qs = ask({"kind": "alone", "mate_dist": 2000, "seen_by": 2})
        self.assertEqual([(q["q"], q["answer"], q["jump"]) for q in qs], [
            ("Teammate?", 1, 0), ("Watchers?", 1, 2)])
        self.assertIn("Trade: 2000u > 1200u", qs[0]["hint"])
        self.assertEqual(ask({"kind": "caught", "mate_dist": 300, "seen_by": 1})[1]["hint"],
                         "👁 1 → 🫵")
        qs = ask({"kind": "crossfire", "mate_dist": None})
        self.assertEqual((len(qs), qs[0]["answer"], qs[0]["why"]), (1, 2, "🤝 ✗"))
        self.assertEqual(ask({"kind": "caught", "mate_dist": 100})[0]["answer"], 0)

    def test_trade_by_sight(self) -> None:
        """kuhy, 2026-12-19: 734 u underground was not "close enough to trade": the mates' sight decides."""
        q = ask({"kind": "alone", "mate_dist": 734, "mate_saw": None})[0]
        self.assertEqual((q["q"], q["answer"], q["why"]),
                         ("Traded?", 1, "🤝 734u · 👁 ✗"))
        self.assertIn("👁 ✗ (−1…+3s)", q["hint"])
        q = ask({"kind": "caught", "mate_dist": 370, "mate_saw": 0.56})[0]
        self.assertEqual((q["answer"], q["why"]), (0, "👁 +0.6s"))
        self.assertEqual(q["hint"], "🤝 370u · 👁 +0.6s")
        self.assertEqual(ask({"kind": "caught", "mate_dist": 70, "mate_saw": -0.75})[0]["why"],
                         "👁 -0.8s")
        self.assertEqual(ask({"kind": "alone", "mate_dist": 2000, "mate_saw": None})[0]["answer"], 2)
        q = ask({"kind": "alone", "mate_dist": None, "mate_saw": None})[0]
        self.assertEqual((q["answer"], q["hint"]), (3, "Clutch: 🤝 ✗"))
        self.assertTrue(ask({"kind": "opening", "mate_dist": 400, "mate_saw": None})[0]["hint"].endswith("🤝 400u · 👁 ✗"))
        self.assertTrue(ask({"kind": "opening", "mate_dist": 400, "mate_saw": 1.0})[0]["hint"].endswith("🤝 400u · 👁 ✓"))

    def test_flank(self) -> None:
        for off, answer in ((10.0, 0), (100.0, 1), (170.0, 2)):
            q = ask({"kind": "flank", "mate_dist": 100}, {"off": off})[-1]
            self.assertEqual((q["q"], q["answer"], q["jump"]), ("Angle?", answer, 1))
        self.assertEqual(len(ask({"kind": "flank", "mate_dist": 100}, {"off": None})), 1)

    def test_utility_spot_opening(self) -> None:
        qs = ask({"kind": "utility", "held": ["flashbang", "HE"]}, facts={"nades": ["smokegrenade"]})
        self.assertEqual([q["answer"] for q in qs], [2, None, None])
        self.assertIn("➚ smokegrenade", qs[0]["hint"])
        self.assertEqual(qs[2]["q"], "Traded?")  # an old flag: his own call
        qs = ask({"kind": "utility"})
        self.assertEqual((qs[0]["answer"], qs[0]["why"]), (0, "✗"))
        self.assertIn("➚ ✗", qs[0]["hint"])
        qs = ask({"kind": "spot", "why": "3rd of your 3 deaths at Mid", "mate_dist": 100})
        self.assertEqual(qs[-1]["q"], "Change?")
        qs = ask({"kind": "opening", "mate_dist": 400})
        self.assertEqual([q["q"] for q in qs], ["Entry?"])
        self.assertIn("🤝 400u", qs[0]["hint"])
        self.assertEqual(ask({"why": "lost opening duel"})[0]["hint"],
                         "First ☠: 4v5")


if __name__ == "__main__":
    unittest.main()
