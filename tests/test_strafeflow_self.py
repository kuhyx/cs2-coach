"""coach.strafeflowself: the flow at his own pace, no cues (review 1797522918)."""
from __future__ import annotations

import unittest
import unittest.mock

from coach import strafeflow as F
from coach import strafeflowself as S
from tests.test_strafeflow import own, played, stop

TOP = 215


class SessionTest(unittest.TestCase):
    def test_his_own_pace_by_default_the_cues_on_request(self) -> None:
        with unittest.mock.patch.object(F, "past_rows", return_value=[]):
            self.assertEqual(F.session("de_dust2")["pace"], "self")
            cued = F.session("de_dust2", pace="cue", self_after=18)
        self.assertEqual((cued["pace"], cued["self_after"]), ("cue", 18))


class ScoreTest(unittest.TestCase):
    def test_self_stops_count_but_have_no_level(self) -> None:
        rs = [{**stop("clean", 1), "level": 1}, {**stop("clean", 2), "level": 1}, *own()]
        g = F.score(rs)
        self.assertEqual((g["stops"], g["clean"], g["level"]), (12, 7, 1))
        self.assertEqual(g["bests"], {"fast": 2, "self": 2})  # a run starts over at the pace change
        self.assertEqual(F.standing(rs), (1, [0, 2, 0]))
        self.assertEqual(F.standing(own()), (0, [0, 0, 0]))
        self.assertTrue(S.self_paced(own()[0]))
        self.assertFalse(S.self_paced(stop("clean", 1)))


class RollTest(unittest.TestCase):
    def test_a_tap_within_32_ms_of_the_release_or_before_it_is_a_roll(self) -> None:
        """Review 1797772732: stop 1, gap 0 ms, run peak 172 u/s (= 0.8 x 215) was LATE TAP. Review
        1797861550: a 2-tick gap (31 ms) was LATE TAP on stops 15, 18 and 28: 2 ticks are a roll."""
        self.assertEqual([S.rolled(g) for g in (0, -20, 16, 31, 32, 33, 47, 94, None)],
                         [True, True, True, True, True, False, False, False, False])
        self.assertEqual((round(S.AT_SPEED * TOP), round(S.SYNC_PEAK * TOP, 2)), (172, 182.75))


class SelfChecksTest(unittest.TestCase):
    def failed(self, rs: list[dict]) -> list[str]:
        return [name for name, ok in S.test_checks(rs, TOP) if not ok]

    def test_the_self_test_s_own_stops(self) -> None:
        good = own(4)
        self.assertEqual(self.failed(good), [])
        self.assertEqual(self.failed(played()), [])
        judged = "self pace: his own stops were judged, no cue"
        clean = "self pace: a dead stop after a run at speed was clean, timed from the tap"
        let_go = "self pace: letting go was not clean (let_go)"
        late = "self pace: a tap after he had slowed was late_tap, not clean, still a stop from speed"
        short = "self pace: a short run was not judged"
        streak = "self pace: clean stops in a row made the streak"
        blocked = "self pace: a run stopped dead with no counter key was blocked, not judged"
        ding = "self pace: each stop played its result's sound, one for clean, another for the rest"
        self.assertEqual(self.failed(good[:-5]), [judged, late, blocked])
        self.assertEqual(self.failed([{**r, "level_best": 2} if i == 0 else r for i, r in enumerate(good)]), [judged])
        self.assertEqual(self.failed([{**r, "stop_ms": 160} if r["clean"] else r for r in good]), [clean])
        self.assertEqual(self.failed([{**r, "cue_speed": 150} if r["clean"] else r for r in good]), [clean])
        self.assertEqual(self.failed([{**r, "result": "slow"} if r["result"] == "let_go" else r for r in good]), [let_go])
        for fault in ({"in_sync": False}, {"cue_speed": 150}):
            self.assertEqual(self.failed([{**r, **fault} if r["result"] == "late_tap" else r for r in good]), [late], fault)
        self.assertEqual(self.failed([{**r, "clean": True, "streak": 5, "sound": "UI.ArmsRace.Kill1"} if r["result"] == "late_tap" else r for r in good]), [late, streak])
        self.assertEqual(self.failed([{**r, "streak": 1} if r["result"] == "late_tap" else r for r in good]), [late, streak])
        self.assertEqual(self.failed([{**r, "result": "let_go"} if r["result"] == "late_tap" else r for r in good]), [late])
        self.assertEqual(self.failed([{**r, "gap_ms": 31} if r["result"] == "late_tap" else r for r in good]), [late])
        self.assertEqual(self.failed([{**r, "short": 2} if i == 9 else r for i, r in enumerate(good)]), [short])
        self.assertEqual(self.failed([{**r, "peak": 182} if i == 2 else r for i, r in enumerate(good)]), [short])
        self.assertEqual(self.failed([{**r, "peak": 150} if i == 2 else r for i, r in enumerate(good)]), [short])
        self.assertEqual(self.failed([{**r, "blocked": 0} for r in good]), [blocked])
        self.assertEqual(self.failed([{**r, "streak": 5} if i == 2 else r for i, r in enumerate(good)]), [streak])
        self.assertEqual(self.failed([{**r, "streak": 1} if r["clean"] else r for r in good]), [streak])
        self.assertEqual(self.failed([stop("clean", 1)]), [judged, ding, clean, let_go, late, short, blocked, streak])


if __name__ == "__main__":
    unittest.main()
