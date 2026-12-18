"""coach.tradedrill self-test checks: a missed spot again at once, up to 3 tries in a row (TradeDrill Model.cs
Progress.Next), and the staged late kill (TradeDrill.Test.cs)."""
from __future__ import annotations

import unittest

from coach import tradedrill as T
from coach import tradepark as P


def rep(spot: int, result: str, run: int | None) -> dict:
    r = {"spot": spot, "result": result, "traded": result == "traded"}
    return r if run is None else r | {"run": run}


def late(rows: list[dict]) -> bool:
    return dict(T.test_checks(rows))[T.LATE]


class BlockTest(unittest.TestCase):
    def test_a_miss_brings_its_spot_again_until_a_trade(self) -> None:
        self.assertTrue(P.blocks([rep(1, "missed_unseen", 1), rep(1, "lost", 2), rep(1, "traded", 3),
                                  rep(2, "traded", 1)]))
        self.assertTrue(P.blocks([rep(1, "traded", 1), rep(2, "missed_late", 1), rep(2, "traded", 2),
                                  rep(1, "lost", 1)]))

    def test_the_third_try_moves_on(self) -> None:
        three = [rep(1, "lost", 1), rep(1, "missed_noshot", 2), rep(1, "lost", 3)]
        self.assertTrue(P.blocks([*three, rep(2, "lost", 1), rep(2, "traded", 2)]))
        self.assertFalse(P.blocks([*three, rep(1, "lost", 4)]))  # a 4th try in a row
        self.assertTrue(P.blocks([*three, rep(1, "traded", 1)]))  # the only spot left: a new block

    def test_moving_on_after_a_miss_or_a_wrong_run_fails(self) -> None:
        self.assertFalse(P.blocks([rep(1, "lost", 1), rep(2, "traded", 1)]))  # left the spot
        self.assertFalse(P.blocks([rep(1, "lost", 1), rep(1, "traded", 1)]))  # its run not counted on
        self.assertFalse(P.blocks([rep(1, "traded", 1), rep(2, "lost", 2), rep(2, "traded", 3)]))  # a trade ends a block

    def test_no_repeat_seen_fails(self) -> None:
        self.assertFalse(P.blocks([]))
        self.assertFalse(P.blocks([rep(1, "traded", 1), rep(2, "traded", 1)]))
        self.assertFalse(P.blocks([rep(1, "lost", None), rep(1, "traded", None)]))  # an old plugin: no run logged


class LateTest(unittest.TestCase):
    def test_a_late_kill_row_inside_two_seconds(self) -> None:
        self.assertTrue(late([{"event": "late_kill", "spot": 1, "late_s": 0.5}]))
        self.assertTrue(late([{"event": "late_kill", "spot": 1, "late_s": 2.0}]))
        self.assertFalse(late([{"event": "late_kill", "spot": 1, "late_s": 0.0}]))
        self.assertFalse(late([{"event": "late_kill", "spot": 1, "late_s": 2.4}]))
        self.assertFalse(late([{"event": "late_kill", "spot": 1}, {"event": "complete", "late_s": 1.0}]))


if __name__ == "__main__":
    unittest.main()
