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
            ("Where was your nearest teammate?", 1, 0), ("How many enemies could see you?", 1, 2)])
        self.assertIn("2000 u away (a trade needs under 1200 u)", qs[0]["hint"])
        self.assertEqual(ask({"kind": "caught", "mate_dist": 300, "seen_by": 1})[1]["hint"],
                         "1 enemy had you in sight a tick before you died")
        qs = ask({"kind": "crossfire", "mate_dist": None})
        self.assertEqual((len(qs), qs[0]["answer"], qs[0]["why"]), (1, 2, "no teammate alive"))
        self.assertEqual(ask({"kind": "caught", "mate_dist": 100})[0]["answer"], 0)

    def test_trade_by_sight(self) -> None:
        """kuhy, 2026-12-19: 734 u underground was not "close enough to trade": the mates' sight decides."""
        q = ask({"kind": "alone", "mate_dist": 734, "mate_saw": None})[0]
        self.assertEqual((q["q"], q["answer"], q["why"]),
                         ("Could a teammate trade you?", 1, "nearest teammate 734 u away, none saw him"))
        self.assertIn("no teammate had your killer in sight from 1 s before you died to 3 s after", q["hint"])
        q = ask({"kind": "caught", "mate_dist": 370, "mate_saw": 0.56})[0]
        self.assertEqual((q["answer"], q["why"]), (0, "a teammate saw him 0.6 s after you died"))
        self.assertIn("a trade was on", q["hint"])
        self.assertEqual(ask({"kind": "caught", "mate_dist": 70, "mate_saw": -0.75})[0]["why"],
                         "a teammate saw him 0.8 s before you died")
        self.assertEqual(ask({"kind": "alone", "mate_dist": 2000, "mate_saw": None})[0]["answer"], 2)
        q = ask({"kind": "alone", "mate_dist": None, "mate_saw": None})[0]
        self.assertEqual((q["answer"], q["hint"]), (3, "Every teammate was dead: a clutch, nobody to trade you"))
        self.assertTrue(ask({"kind": "opening", "mate_dist": 400, "mate_saw": None})[0]["hint"].endswith(
            "400 u away, and no teammate saw your killer"))
        self.assertTrue(ask({"kind": "opening", "mate_dist": 400, "mate_saw": 1.0})[0]["hint"].endswith(
            "and a teammate saw your killer"))

    def test_flank(self) -> None:
        for off, answer in ((10.0, 0), (100.0, 1), (170.0, 2)):
            q = ask({"kind": "flank", "mate_dist": 100}, {"off": off})[-1]
            self.assertEqual((q["q"], q["answer"], q["jump"]), ("Where did he shoot you from?", answer, 1))
        self.assertEqual(len(ask({"kind": "flank", "mate_dist": 100}, {"off": None})), 1)

    def test_utility_spot_opening(self) -> None:
        qs = ask({"kind": "utility", "held": ["flashbang", "HE"]}, facts={"nades": ["smokegrenade"]})
        self.assertEqual([q["answer"] for q in qs], [2, None, None])
        self.assertIn("you threw smokegrenade before it", qs[0]["hint"])
        self.assertEqual(qs[2]["q"], "Could a teammate trade you?")  # an old flag: his own call
        qs = ask({"kind": "utility"})
        self.assertEqual((qs[0]["answer"], qs[0]["why"]), (0, "none"))
        self.assertIn("you threw nothing that round", qs[0]["hint"])
        qs = ask({"kind": "spot", "why": "3rd of your 3 deaths at Mid", "mate_dist": 100})
        self.assertEqual(qs[-1]["q"], "You keep dying here. What would you change?")
        qs = ask({"kind": "opening", "mate_dist": 400})
        self.assertEqual([q["q"] for q in qs], ["Did you have to take this duel first?"])
        self.assertIn("nearest teammate was 400 u away", qs[0]["hint"])
        self.assertEqual(ask({"why": "lost opening duel"})[0]["hint"],
                         "The round's first death: your team played 4 v 5 from here")


if __name__ == "__main__":
    unittest.main()
