"""coach.fightcall: "Should you have taken this fight?" first in every death kind's guide."""
from __future__ import annotations

import unittest

from coach import fightcall as C
from coach import roundguide as R
from tests.test_roundguide import FLAG, report

LOST = "died with $7850 of gear at 1 v 5 in a round you lost: saved, it was your next buy"


def flag(alive: list | None = None, gear: int | None = 5000, **kw: object) -> dict:
    return {"kind": "utility", **({"eco": {"gear": gear, "alive": alive}} if alive is not None else {}), **kw}


class FightTest(unittest.TestCase):
    def test_his_rounds(self) -> None:  # the plan's P4 rounds, eco.alive = [his mates, the enemies], HP from the trace
        for name, f, hp, want, why in [
                ("D2a r5", flag([0, 5], 7850, also=[LOST]), 100, 2, "1 v 5, $7850 of gear in a round you lost"),
                ("D2a r9", flag([0, 3], 5800, won=False), 100, 2, "1 v 3, $5800 of gear in a round you lost"),
                ("D2a r18", flag([4, 2], 4500), 34, 1, "5 v 2, 34 HP"),
                ("Mirage r12", flag([2, 1], 5400), 6, 1, "3 v 1, 6 HP"),
                ("Mirage r19", flag([4, 1], 5600), 100, 1, "5 v 1, 100 HP"),
                ("Mirage r3", flag([3, 4], 2450), 100, None, "4 v 4, 100 HP"),
                ("D2a r2", flag([0, 4], 300, won=False), 86, None, "1 v 4, 86 HP"),  # no gun to save: his call
                ("won, rich, down", flag([0, 4], 7000, won=True), 100, None, "1 v 4, 100 HP")]:
            with self.subTest(name):
                q = C.question(f, hp)
                self.assertEqual((q["q"], q["options"], q["answer"], q["why"], q["jump"]), (C.Q, C.OPTIONS, want, why, 0))

    def test_hint(self) -> None:
        q = C.question(flag([0, 5], 7850, also=[LOST]), 100)
        self.assertEqual(q["hint"], "A tick before you died it was 1 of you against 5; you had 100 HP 4 s before you died;"
                                    " you carried $7850 of gear (a rifle and armor cost about $3700); your team lost the round."
                                    " Hold with more men or under 40 HP; save a full buy 2 or more down")
        self.assertIn("your team won the round", C.question(flag([1, 1], won=True), None)["hint"])
        q = C.question(flag(), 30)  # no eco: HP alone
        self.assertEqual((q["answer"], q["why"]), (1, "30 HP"))
        self.assertTrue(q["hint"].startswith("You had 30 HP 4 s before you died; the round's result is not known."))
        self.assertEqual(C.question(flag([1, 1], None), None)["why"], "2 v 1")
        self.assertNotIn("gear", C.question(flag([1, 1], None), None)["hint"].split(".")[0])

    def test_no_facts_no_question(self) -> None:
        self.assertIsNone(C.question(flag(), None))
        self.assertIsNone(C.question(flag([None, 3]), None))
        qs = [{"q": "x"}]
        C.first(flag(), None, qs)
        self.assertEqual(qs, [{"q": "x"}])
        C.first(flag([1, 1]), None, qs)
        self.assertEqual([q["q"] for q in qs], [C.Q, "x"])

    def test_won(self) -> None:
        self.assertIs(C.won({"won": True}), True)
        self.assertIs(C.won({"won": False, "also": []}), False)
        self.assertIs(C.won({"why": LOST}), False)  # an old report: only the save reason says so
        self.assertIsNone(C.won({"also": ["died alone"]}))

    def test_in_the_guide(self) -> None:
        g = R.guide(report([-0.5], [-0.75]), FLAG | {"kind": "alone", "eco": {"gear": 4000, "alive": [3, 1]}, "won": True})
        self.assertEqual((g["questions"][0]["q"], g["questions"][0]["answer"], g["questions"][0]["why"]),
                         (C.Q, 1, "4 v 1, 76 HP"))
        self.assertEqual(sum(q["q"] == C.Q for q in g["questions"]), 1)
        trade = R.guide({"trade_chances": [{"tick": 10_000 + R.FLAG_LEAD, "me": {}, "killer": {}}]},
                        {"tick": 10_000, "kind": "trade", "round": 3})
        self.assertNotIn(C.Q, [q["q"] for q in trade["questions"]])  # no alive count or HP of his on a trade


if __name__ == "__main__":
    unittest.main()
