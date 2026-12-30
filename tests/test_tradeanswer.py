"""coach.tradeanswer: the demo's answer to "Could you trade him?" (plan review-plan-2026-12-19, idea R4)."""
from __future__ import annotations

import unittest

from coach import roundguide as R
from coach import tradeanswer as A

DEATH = 20_000
FLAG = {"tick": 10_000, "death_tick": DEATH, "round": 3, "kind": "trade"}


def chance(**kw) -> dict:
    return {"tick": DEATH, "dist": 300, "killer_dist": 800, "seen_s": 1.5, "me": {}, "killer": {}} | kw


class TestAnswer(unittest.TestCase):
    def test_order(self) -> None:
        self.assertEqual(A.answer(chance()), (A.YES, "🤝 300u · ☠ 800u · 👁 +1.5s"))
        self.assertIn("👁 0s", A.answer(chance(seen_s=0.05))[1])
        self.assertEqual(A.answer(chance(seen_s=None, busy=2, killer_dz=300))[0], A.NO_SIGHT)
        self.assertEqual(A.answer(chance(busy=1)), (A.BUSY, "👁 +1"))
        self.assertEqual(A.answer(chance(busy=2, killer_dz=-117)), (A.BUSY, "👁 +2 · ☠ ↓117u"))
        self.assertEqual(A.answer(chance(killer_dz=97, killer_dist=2000)), (A.BUSY, "☠ ↑97u"))
        self.assertEqual(A.answer(chance(killer_dz=96))[0], A.YES)  # LEVEL_DZ itself is the same level
        self.assertEqual(A.answer(chance(killer_dist=1401)), (A.FAR, "☠ 1401u > 1400u"))
        self.assertEqual(A.answer(chance(killer_dist=1400))[0], A.YES)
        self.assertEqual(A.answer(chance(busy=True, killer_dz="x", killer_dist=None))[0], A.YES)  # junk counts as 0

    def test_his_disputed_rounds(self) -> None:
        """His demos' chances (reports/matches, 2026-12-19) as the plan's rounds name them."""
        d2a_r1 = chance(seen_s=0.0, dist=38, killer_dist=796, busy=2, killer_dz=117)  # "2 enemies in front of me"
        mirage_r7 = chance(seen_s=None, dist=639, killer_dist=921, killer_dz=5)
        a411_r19 = chance(seen_s=1.38, dist=272, killer_dist=839, busy=0, killer_dz=68)
        self.assertEqual([A.answer(c)[0] for c in (d2a_r1, mirage_r7, a411_r19)], [A.BUSY, A.NO_SIGHT, A.YES])

    def test_guide(self) -> None:
        q = R.guide({"trade_chances": [chance(busy=2, killer_dz=117)]}, FLAG)["questions"][0]
        self.assertEqual((q["options"][q["answer"]], q["jump"]), ("Busy", 2))
        self.assertEqual(q["hint"], "🤝 300u · ☠ 800u ↑117u · 👁 +1.5s · 👁 +2")
        q = R.guide({"trade_chances": [chance(seen_s=None, killer_dz=-20)]}, FLAG)["questions"][0]
        self.assertEqual(q["options"][q["answer"]], "Unseen")
        self.assertEqual(q["hint"], "🤝 300u · ☠ 800u · 👁 ✗")
        self.assertEqual(q["jump"], 1)


if __name__ == "__main__":
    unittest.main()
