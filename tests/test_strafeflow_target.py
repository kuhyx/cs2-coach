"""coach.strafeflowtarget: a gap target that steps down, so 0 % still shows progress (review 1797772732)."""
from __future__ import annotations

import unittest
import unittest.mock

from coach import strafeflow as F
from coach import strafeflowtarget as T
from tests.test_strafeflow import own, played


def gap(ms: int | None, session: str = "s1", target: int | None = None) -> dict:
    return {"result": "late_tap" if ms is not None else "let_go", "pace": "self", "gap_ms": ms, "session": session,
            "gap_target": target}


class StartTest(unittest.TestCase):
    def test_his_last_self_session_s_median_minus_15_at_least_32(self) -> None:
        self.assertIsNone(T.start([]))
        self.assertIsNone(T.start([{**gap(90), "pace": "cue"}, gap(None)]))
        rows = [gap(200, "s0"), gap(200, "s0"), gap(94), gap(90), gap(None), gap(100), {"event": "complete", "session": "s1"}]
        self.assertEqual(T.start(rows), 79)
        self.assertEqual(T.start([gap(30), gap(41)]), 32)   # the median 35.5, under 47: the floor, 2 ticks

    def test_session_json_gets_it_at_his_own_pace(self) -> None:
        with unittest.mock.patch.object(F, "past_rows", return_value=[gap(94)]):
            self.assertEqual(F.session("de_dust2")["gap_target"], 79)
            self.assertNotIn("gap_target", F.session("de_dust2", pace="cue"))
            self.assertEqual(F.session("de_dust2", gap_target=50)["gap_target"], 50)
        with unittest.mock.patch.object(F, "past_rows", return_value=[]):
            self.assertNotIn("gap_target", F.session("de_dust2"))


class LadderTest(unittest.TestCase):
    def test_down_15_after_5_hits_in_a_row_never_under_30(self) -> None:
        self.assertEqual(T.ladder(79, [gap(0)] * 25), [79] * 5 + [64] * 5 + [49] * 5 + [34] * 5 + [32] * 6)
        self.assertEqual(T.ladder(79, [gap(0)] * 4 + [gap(None)] + [gap(80)] + [gap(0)] * 4), [79] * 11)
        self.assertFalse(T.hit(gap(80, target=79)))
        self.assertTrue(T.hit(gap(-20, target=79)))
        self.assertFalse(T.hit(gap(None, target=79)))
        self.assertFalse(T.hit(gap(10)))


class StatsTest(unittest.TestCase):
    def test_the_end_row_s_or_from_the_stops(self) -> None:
        stops = [gap(10, target=79)] * 5 + [gap(70, target=64), gap(None, target=64)]
        end = {"event": "complete", "gap_target_start": 79, "gap_target_end": 49, "gap_hits": 9}
        self.assertEqual(T.stats(stops, end), {"gap_target_start": 79, "gap_target_end": 49, "gap_hits": 9})
        self.assertEqual(T.stats(stops, {}), {"gap_target_start": 79, "gap_target_end": 64, "gap_hits": 5})
        self.assertEqual(T.stats([gap(10)], {}), {"gap_target_start": None, "gap_target_end": None, "gap_hits": None})
        g = F.score([*stops, end])
        self.assertEqual((g["gap_target_start"], g["gap_target_end"], g["gap_hits"]), (79, 49, 9))

    def test_the_review_s_line(self) -> None:
        aim = {"gap_target_start": 79, "gap_target_end": 49, "gap_hits": 12}
        self.assertEqual(T.line(aim), "gap target 79 > 49 ms (12 hits)")
        side = {"sides": {"A": {"synced": 20, "tap_pct": 50.0, "let_go_pct": 10.0, "late_tap_pct": 40.0}}}
        self.assertEqual(T.line(side | aim), "A runs 50.0 % taps, 10.0 % let go, 40.0 % late (20 stops); gap target 79 > 49 ms (12 hits)")
        self.assertEqual(T.line(side), "A runs 50.0 % taps, 10.0 % let go, 40.0 % late (20 stops)")
        self.assertIsNone(T.line({"gap_target_start": None}))


class SelfTestChecksTest(unittest.TestCase):
    def failed(self, rs: list[dict]) -> list[str]:
        return [name for name, ok in T.test_checks(rs) if not ok]

    def test_the_bot_s_ladder_and_result_line(self) -> None:
        good = own()
        self.assertEqual([r["gap_target"] for r in good], [47] * 8 + [32] * 2)
        self.assertEqual(self.failed(played()), [])
        judged, told = (n for n, _ in T.test_checks(good))
        self.assertEqual(self.failed([{**r, "gap_target": 47} for r in good]), [judged, told])    # never down
        self.assertEqual(self.failed([{**r, "gap_hit": not r["gap_hit"]} if i == 0 else r for i, r in enumerate(good)]), [judged])
        self.assertEqual(self.failed(good[:5]), [judged])                                          # 4 hits only
        self.assertEqual(self.failed([{**r, "said": "CLEAN · gap 0 ms"} if i == 0 else r for i, r in enumerate(good)]), [told])
        self.assertEqual(self.failed([{**r, "said": "LET GO · 230 ms ✗47"} if i == 1 else r for i, r in enumerate(good)]), [told])
        self.assertEqual(self.failed([{**r, "said": None} if i == 1 else r for i, r in enumerate(good)]), [])
        self.assertEqual(self.failed([{**r, "said": "STREAK 3 ✓32"} if i == 8 else r for i, r in enumerate(good)]), [told])
        self.assertEqual(self.failed([]), [judged, told])

    def test_no_mark_once_the_target_is_the_roll(self) -> None:
        at = {**gap(47, target=32), "said": "LATE 47"}
        self.assertTrue(T.said(at))
        self.assertFalse(T.said({**at, "said": "LATE 47 ✗32"}))
        self.assertTrue(T.said({**gap(31, target=32), "said": "STREAK 3"}))
        self.assertFalse(T.said({**gap(31, target=34), "said": "STREAK 3"}))  # above the roll: still marked
