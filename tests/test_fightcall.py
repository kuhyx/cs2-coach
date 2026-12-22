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

    def test_moved(self) -> None:  # u toward him or across his line in the 3 s before his first shot
        def tr(path: list[tuple[float, float]], shots: list[float] | None = None) -> dict:
            return {"frames": [{"t": round(-4 + i / 4, 2), "me": [x, y, 0, 0, 0], "killer": [1000, 0, 0, 180, 0]}
                               for i, (x, y) in enumerate(path)], "killer_shots": [-0.5, -1.0] if shots is None else shots}
        self.assertEqual(C.moved(tr([(i * 10.0, 0) for i in range(17)])), 120)  # -4.0 .. -1.0: 12 steps of 10 u
        self.assertEqual(C.moved(tr([(-i * 30.0, 0) for i in range(17)])), 0)  # backing away from him (Mirage r9)
        self.assertEqual(C.moved(tr([(0, i * 5.0) for i in range(17)])), 60)  # sideways counts too
        self.assertEqual(C.moved(tr([(0, 0)] * 8 + [(30, 40)] * 9, [])), 50)  # no shot of his: -3.0 .. the death
        self.assertEqual(C.moved(tr([(0, 0), (500, 0)], [-3.9])), None)  # one frame in the window
        self.assertEqual(C.moved(None), None)

    def test_a_hold_with_more_men(self) -> None:  # plan 2026-12-22, F3: the headcount alone doesn't make it a No
        held = {"frames": [{"t": -3.0 + i, "me": [i * 10, 0, 0, 0, 0], "killer": [900, 0, 0, 0, 0]} for i in range(4)],
                "killer_shots": [0.0]}
        push = held | {"frames": [f | {"me": [i * 100, 0, 0, 0, 0]} for i, f in enumerate(held["frames"])]}
        for name, f, hp, tr, want, why in [
                ("D2a r12", flag([4, 4]), 100, held, None, f"5 v 4, 100 HP, {C.ASK}"),
                ("411 r1", flag([4, 3]), 93, push, 1, "5 v 3, 93 HP"),  # going in with his team: a push
                ("D2a r17", flag([3, 3]), 33, held, 1, "4 v 3, 33 HP"),  # under 40 HP: No however he held
                ("no HP", flag([3, 3]), None, held, 1, "4 v 3"),
                ("save", flag([0, 5], 7850, also=[LOST]), 100, held, 2, "1 v 5, $7850 of gear in a round you lost"),
                ("no trace", flag([3, 3]), 100, None, 1, "4 v 3, 100 HP")]:
            with self.subTest(name):
                q = C.question(f, hp, tr)
                self.assertEqual((q["answer"], q["why"]), (want, why))
        q = C.question(flag([4, 4], won=False), 100, held)
        self.assertEqual(q["hint"], "A tick before you died it was 5 of you against 4; you had 100 HP 4 s before you died;"
                                    " in the 3 s before his first shot you moved 30 u toward him or sideways;"
                                    " you carried $5000 of gear (a rifle and armor cost about $3700); your team lost the round."
                                    " With more men a hold is right; check how you held: one step from cover, or a mate on the"
                                    " same angle")
        self.assertIn("you moved 300 u toward him or sideways: a peek or a push;", C.question(flag([4, 3]), 93, push)["hint"])
        self.assertIn("in the 3 s before you died", C.question(flag([4, 3]), 93, held | {"killer_shots": []})["hint"])

    def test_in_the_guide(self) -> None:
        f = FLAG | {"kind": "alone", "eco": {"gear": 4000, "alive": [3, 1]}, "won": True}
        g = R.guide(report([-0.5], [-0.75], step=30), f)  # 120 u toward him: a push
        self.assertEqual((g["questions"][0]["q"], g["questions"][0]["answer"], g["questions"][0]["why"]),
                         (C.Q, 1, "4 v 1, 76 HP"))
        self.assertEqual(sum(q["q"] == C.Q for q in g["questions"]), 1)
        g = R.guide(report([-0.5], [-0.75]), f)  # standing: a hold, his own call
        self.assertEqual((g["questions"][0]["answer"], g["questions"][0]["why"]), (None, f"4 v 1, 76 HP, {C.ASK}"))
        trade = R.guide({"trade_chances": [{"tick": 10_000 + R.FLAG_LEAD, "me": {}, "killer": {}}]},
                        {"tick": 10_000, "kind": "trade", "round": 3})
        self.assertNotIn(C.Q, [q["q"] for q in trade["questions"]])  # no alive count or HP of his on a trade


if __name__ == "__main__":
    unittest.main()
