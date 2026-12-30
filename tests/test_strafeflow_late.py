"""coach.strafeflowlate: a late tap is timed too (review 1797861550)."""
from __future__ import annotations

import unittest

from coach import strafeflow as F
from coach import strafeflowlate as L
from coach import strafeflowtarget as T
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
        self.assertEqual(L.stats([]), {"late_under_ms": None, "late_tap_v": None, "under_by_gap": []} | L.under([]))

    def test_score_has_them(self) -> None:
        g = F.score([*own(), {"t": 200.0, "event": "complete", "stops": 6}])
        self.assertEqual((g["late_under_ms"], g["late_tap_v"]), (76, 129))
        self.assertEqual(g["under_by_gap"], [{"ticks": 0, "n": 5, "gap_ms": 0, "under_ms": 16},
                                             {"ticks": 3, "n": 3, "gap_ms": 47, "under_ms": 76}])


class ChecksTest(unittest.TestCase):
    NAME = "late tap: its row says its speed at the tap and its release to under the limit"

    def failed(self, rs: list[dict]) -> list[str]:
        return [name for name, ok in L.test_checks(rs) if not ok]

    def test_the_bot_s_late_taps_are_timed(self) -> None:
        good = own()
        self.assertEqual(self.failed(good), [])
        self.assertEqual(F.TEST_FIELDS.count("tap_v") + F.TEST_FIELDS.count("under_ms"), 2)
        for fault in ({"tap_v": None}, {"tap_v": 172}, {"tap_v": 70, "limit": 73.1}, {"under_ms": None},
                      {"under_ms": 46}, {"under_ms": 211}, {"gap_ms": None}):
            self.assertEqual(self.failed([{**r, **fault} if r["result"] == "late_tap" else r for r in good]), [self.NAME], fault)
        self.assertEqual(self.failed([{**r, "tap_v": 129} if r["result"] == "clean" else r for r in good]), [self.NAME])
        self.assertEqual(self.failed([r for r in good if r["result"] != "late_tap"]), [self.NAME])


class FastTest(unittest.TestCase):
    def test_the_time_from_lifting_the_run_key_is_at_most_100_ms(self) -> None:
        self.assertTrue(L.fast(tap("late_tap", 47, 100, 140)))  # under_ms, not stop_ms
        self.assertFalse(L.fast(tap("late_tap", 62, 109, 140)))
        self.assertFalse(L.fast(tap("late_tap", 62, None, 140)))  # never under
        self.assertTrue(L.fast(tap("let_go", None, 16)))
        self.assertFalse(L.fast(tap("let_go", None, 203)))
        self.assertFalse(L.fast(tap("let_go", None, None)))  # the run key never up
        self.assertTrue(L.fast(tap("clean", -16, None)))  # under before the lift
        self.assertFalse(L.fast(tap("clean", 16, None)))
        self.assertFalse(L.fast(tap("late", -16, None)))  # never under

    def test_the_share_of_synced_self_stops_and_the_report_line(self) -> None:
        a = [{**r, "dir": "A"} for r in (tap("clean", 31, 94), tap("late_tap", 47, 94, 140), tap("let_go", None, 203))]
        rs = a + [{**tap("late_tap", 47, 125, 140), "dir": "D"},
                  {**tap("clean", 16, 50), "dir": "D", "in_sync": False}, stop("clean", 1)]
        g = F.score([*rs, {"event": "complete"}])
        self.assertEqual((g["under_100_fast"], g["under_100_n"], g["under_100_pct"]), (2, 4, 50.0))
        self.assertEqual(g["under_100_sides"], {"A": 66.7, "D": 0.0})
        self.assertEqual(L.line(g), "fast enough to shoot (under 73 u/s within 100 ms of lifting the run key): "
                                    "2 of 4, 50.0 %; A runs 66.7 %, D runs 0.0 %")
        self.assertIn(L.line(g), T.line(g))
        self.assertEqual(L.line(L.under(a)).split("; ")[1], "A runs 66.7 %")

    def test_no_self_stops_or_rows_from_before_the_field_give_none_not_zero(self) -> None:
        old = tap("late_tap", 47, 94, 140)
        del old["under_ms"]
        older = tap("clean", 31, 94)
        del older["release_ms"]
        for rs in ([], [stop("clean", 1)], [tap("clean", 31, 94), old], [older]):
            g = L.under(rs)
            self.assertEqual((g["under_100_pct"], g["under_100_fast"], g["under_100_n"]), (None, None, None))
            self.assertEqual(g["under_100_sides"], {"A": None, "D": None})
            self.assertIsNone(L.line(g))

if __name__ == "__main__":
    unittest.main()
