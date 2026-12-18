"""The trade drill's knife guard (review 1797606066): coach.tradeknife, its rule as TradeDrill.Knife.cs."""
from __future__ import annotations

import unittest

from coach import tradedrill as T
from coach import tradeknife as K
from coach.paths import ROOT


def rep(result: str, knifed: object = False) -> dict:
    return {"result": result, "traded": result == "traded", "knifed": knifed}


class RuleTest(unittest.TestCase):
    def test_counted_in_the_score(self) -> None:
        g = T.score([rep("traded"), rep("lost", True), rep("knifed", True), {"result": "lost"}])
        self.assertEqual((g["knifed"], g["traded"], g["results"]["knifed"]), (2, 1, 1))

    def test_the_self_tests_3rd_rep_alone_knifed_and_no_trade(self) -> None:
        self.assertTrue(K.knife_ok([rep("traded"), rep("lost"), rep("lost", True), rep("traded")]))
        self.assertTrue(K.knife_ok([rep("traded"), rep("lost"), rep("knifed", True)]))
        self.assertFalse(K.knife_ok([rep("traded"), rep("lost")]))                         # too few reps
        self.assertFalse(K.knife_ok([rep("traded"), rep("lost"), rep("lost")]))            # never knifed
        self.assertFalse(K.knife_ok([rep("traded", True), rep("lost"), rep("lost", True)]))  # another one too
        self.assertFalse(K.knife_ok([rep("traded"), rep("lost"), rep("traded", True)]))    # counted as a trade
        self.assertFalse(K.knife_ok([rep("traded"), rep("lost", None), rep("lost", True)]))  # an old plugin's row
        self.assertIn(K.CHECK, dict(T.test_checks([])))


class PluginTest(unittest.TestCase):
    def test_the_plugins_rule(self) -> None:
        cs = (ROOT / "plugins" / "TradeDrill" / "TradeDrill.Knife.cs").read_text()
        self.assertIn(f"KnifeS = {K.KNIFE_S:g}f;", cs)
        self.assertIn(f"p.Tries.Sum() != {K.TEST_REP}) return;", cs)
        self.assertIn('"GUN OUT: no knife in a trade"', cs)
        main = (ROOT / "plugins" / "TradeDrill" / "TradeDrill.cs").read_text()
        self.assertIn('if (_knifed && result == "traded") result = "knifed";', main)
        self.assertIn('["knifed"] = _knifed', main)
        self.assertIn("knifed", T.TEST_FIELDS)


if __name__ == "__main__":
    unittest.main()
