"""coach.strafeflowlate: a late tap is timed too (review 1797861550)."""
from __future__ import annotations

import unittest

from coach import strafeflow as F
from coach import strafeflowlate as L
from tests.test_strafeflow import own, stop


def tap(result: str, gap: int | None, under: int | None, tap_v: int | None = None) -> dict:
    late = result == "late_tap"
    return {**stop(result, 0), "pace": "self", "gap_ms": gap, "limit": 73.1,
            "release_ms": None if late else under, "under_ms": under if late else None, "tap_v": tap_v}


class StatsTest(unittest.TestCase):
    def test_the_late_taps_median_and_each_tick_of_gap(self) -> None:
        rs = [tap("clean", -20, 40), tap("clean", 16, 50), tap("slow", 31, 60), tap("late_tap", 47, 110, 140),
              tap("late_tap", 62, 130, 120), tap("late_tap", 63, 150, 100), tap("late_tap", 78, None, 90),
              tap("let_go", None, 240), {**tap("clean", 16, 50), "pace": "cue"}]
        s = L.stats(rs)
        self.assertEqual((s["late_under_ms"], s["late_tap_v"]), (130, 110))
        self.assertEqual(s["under_by_gap"], [
            {"ticks": 0, "n": 1, "gap_ms": -20, "under_ms": 40}, {"ticks": 1, "n": 1, "gap_ms": 16, "under_ms": 50},
            {"ticks": 2, "n": 1, "gap_ms": 31, "under_ms": 60}, {"ticks": 3, "n": 1, "gap_ms": 47, "under_ms": 110},
            {"ticks": 4, "n": 2, "gap_ms": 62.5, "under_ms": 140}])
        self.assertEqual(L.stats([]), {"late_under_ms": None, "late_tap_v": None, "under_by_gap": []})

    def test_score_has_them(self) -> None:
        g = F.score([*own(), {"t": 200.0, "event": "complete", "stops": 6}])
        self.assertEqual((g["late_under_ms"], g["late_tap_v"]), (76, 129))
        self.assertEqual(g["under_by_gap"], [{"ticks": 0, "n": 5, "gap_ms": 0, "under_ms": 16},
                                             {"ticks": 4, "n": 3, "gap_ms": 60, "under_ms": 76}])


class ChecksTest(unittest.TestCase):
    NAME = "late tap: its row says its speed at the tap and its release to under the limit"

    def failed(self, rs: list[dict]) -> list[str]:
        return [name for name, ok in L.test_checks(rs) if not ok]

    def test_the_bot_s_late_taps_are_timed(self) -> None:
        good = own()
        self.assertEqual(self.failed(good), [])
        self.assertEqual(F.TEST_FIELDS.count("tap_v") + F.TEST_FIELDS.count("under_ms"), 2)
        for fault in ({"tap_v": None}, {"tap_v": 172}, {"tap_v": 70, "limit": 73.1}, {"under_ms": None},
                      {"under_ms": 59}, {"under_ms": 211}, {"gap_ms": None}):
            self.assertEqual(self.failed([{**r, **fault} if r["result"] == "late_tap" else r for r in good]), [self.NAME], fault)
        self.assertEqual(self.failed([{**r, "tap_v": 129} if r["result"] == "clean" else r for r in good]), [self.NAME])
        self.assertEqual(self.failed([r for r in good if r["result"] != "late_tap"]), [self.NAME])


if __name__ == "__main__":
    unittest.main()
