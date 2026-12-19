"""coach.roundout: a grenade or knife in his hand at death drops the guide's aim questions."""
from __future__ import annotations

import unittest

from coach import roundguide as R
from coach import roundout as O
from tests.test_roundguide import FLAG, report

AIM = ["When he started shooting, where was your crosshair?", "Your first shot: were you standing still?"]


class OutTest(unittest.TestCase):
    def test_out(self) -> None:
        for w, want in [("High Explosive Grenade", True), ("Flashbang", True), ("Molotov", True), ("Decoy Grenade", True),
                        ("Incendiary Grenade", True), ("knife_t", True), ("Bowie Knife", True), ("Bayonet", True),
                        ("AK-47", False), ("C4 Explosive", False), (None, False)]:
            with self.subTest(w=w):
                self.assertEqual(O.out({"in_hand": w}), w if want else None)
        self.assertIsNone(O.out({}))  # an old report

    def test_grenade_out_drops_the_aim_questions(self) -> None:  # D2a r20: "3.1° on him" with an HE out
        flag = FLAG | {"kind": "utility", "held": ["HE"], "mate_dist": 300, "in_hand": "High Explosive Grenade"}
        g = R.guide(report([-0.5], [-0.75]), flag)
        self.assertEqual([q["q"] for q in g["questions"]], [
            "Should you have taken this fight?", "Who shot first?", "Why was it out here?", "Which grenades did you still have when you died?",
            "Which one could have won this fight?", "Where was your nearest teammate?"])
        q = g["questions"][2]
        self.assertEqual((q["options"], q["answer"], q["why"], q["jump"]), (O.OPTIONS, None, "", 1))
        self.assertIn("you held the High Explosive Grenade, not a gun", q["hint"])
        self.assertEqual(len(g["jumps"]), 3)  # the stops stay: the other questions' jumps point at them
        self.assertEqual(g["facts"], {"his_gun": "M4A4", "my_gun": "AK-47", "my_hp": 76, "nades": ["flashbang"],
                                      "gap_s": 0.25, "in_hand": "High Explosive Grenade"})

    def test_knife_out_never_fired(self) -> None:
        g = R.guide(report([], [-0.5]), FLAG | {"in_hand": "knife"})
        self.assertEqual([q["q"] for q in g["questions"]], ["Should you have taken this fight?", "Why was it out here?",
                                                            "Could a teammate trade you?"])  # the call stays first
        self.assertEqual(g["questions"][1]["jump"], 1)

    def test_no_duel_asks_at_the_last_stop(self) -> None:
        flag = {"tick": 1, "death_tick": 99_999, "round": 3, "kind": "alone", "mate_dist": 2000, "in_hand": "Flashbang"}
        g = R.guide({}, flag)
        self.assertEqual((g["questions"][0]["q"], g["questions"][0]["jump"]), ("Why was it out here?", 1))
        self.assertEqual(g["facts"]["in_hand"], "Flashbang")

    def test_gun_or_old_report_unchanged(self) -> None:
        old = R.guide(report([-0.5], [-0.75]), FLAG)
        self.assertEqual(R.guide(report([-0.5], [-0.75]), FLAG | {"in_hand": "AK-47"}), old)
        self.assertEqual([q["q"] for q in old["questions"]][2:4], AIM)
