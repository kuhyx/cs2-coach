"""coach.strafeflowsync: the flow's faults apart, in sync or not; taps, releases, overshoots; its gate."""
from __future__ import annotations

import unittest

from coach import strafeflow as F
from coach import strafeflowsync as S
from tests.test_strafeflow import played, stop


def at(result: str, speed: float | None, decel: int | None = None, t: float = 100.0) -> dict:
    return {**stop(result, 0, t=t), "cue_speed": speed, "decel_ms": decel, "keys": True}


END = {"t": 900.0, "event": "complete", "stops": 6}


class SyncedTest(unittest.TestCase):
    def test_at_speed_from_its_cue_speed_unless_the_plugin_says(self) -> None:
        self.assertEqual(S.AT_SPEED * S.TOP, 172)
        self.assertTrue(S.synced({"cue_speed": 172}))
        self.assertFalse(S.synced({"cue_speed": 171}))
        self.assertFalse(S.synced({"cue_speed": None}))
        self.assertFalse(S.synced({}))
        self.assertFalse(S.synced({"cue_speed": 215, "in_sync": False}))
        self.assertTrue(S.synced({"cue_speed": 100, "in_sync": True}))


class FaultsTest(unittest.TestCase):
    def test_his_real_session_reads_out_of_sync_and_releases(self) -> None:
        """Review 1797522918's session: 26 of 68 stops at speed, 24 of them slow, 2 overshoots;
        the other 42 overshoots out of sync. One 0 % before, now what to fix."""
        rs = [at("slow", 250, 400)] * 24 + [at("overshoot", 230, 60)] * 2 + [at("overshoot", 120)] * 42 + [END]
        g = F.score(rs)
        self.assertEqual((g["clean_pct"], g["synced"], g["sync_pct"]), (0.0, 26, 38.2))
        self.assertEqual((g["tap_pct"], g["release_pct"], g["overshoot_pct"], g["sync_decel_ms"]), (0.0, 92.3, 7.7, 400))
        self.assertEqual(F.gate(g), "out of sync: 26 of 68 stops at speed (38.2 %, under 50 %)")

    def test_taps_releases_and_overshoots_among_the_synced(self) -> None:
        rs = [at("clean", 215, 40), at("slow", 215, 230), at("let_go", 215), at("overshoot", 215, 50),
              at("late", 215), at("early", 100, 10),
              {**at("slow", 215, 120), "level": 1}, END]   # fast's "slow" under 0.15 s: a tap
        g = F.score(rs)
        self.assertEqual((g["stops"], g["synced"], g["sync_pct"]), (7, 6, 85.7))
        self.assertEqual((g["tap_pct"], g["release_pct"], g["overshoot_pct"]), (33.3, 33.3, 16.7))
        self.assertEqual(g["sync_decel_ms"], 85.0)   # the early stop's 10 is not his

    def test_no_pct_under_40_synced_stops_before_the_end(self) -> None:
        rs = [at("clean", 215, 40, t=100.0 + i) for i in range(F.MIN_STOPS - 1)] + [at("clean", 100, 40)] * 5
        g = F.score(rs)
        self.assertEqual((g["clean_pct"], g["synced"], g["tap_pct"], g["release_pct"]), (100.0, 39, None, None))
        self.assertEqual(F.score(rs + [at("slow", 215, 300)])["tap_pct"], 97.5)
        self.assertEqual(F.score([])["sync_pct"], None)
        self.assertEqual(F.score([at("clean", 100)])["tap_pct"], None)


class LateTapTest(unittest.TestCase):
    def test_a_tap_after_he_slowed_is_its_own_fault_but_still_a_stop_from_speed(self) -> None:
        """Review 1797611987: 65 of 66 "clean" stops began under 172 u/s; now late_tap, in sync, never a tap."""
        late = {**at("late_tap", 215, None), "clean": False, "in_sync": True}
        rs = [at("clean", 215, 40), at("let_go", 215), late, late, END]
        g = F.score(rs)
        self.assertEqual((g["synced"], g["tap_pct"], g["release_pct"], g["late_tap_pct"]), (4, 25.0, 25.0, 50.0))
        self.assertEqual(F.score(rs[:1] + [at("clean", 215, 40), END])["late_tap_pct"], 0.0)
        self.assertEqual(F.score([late])["late_tap_pct"], None)


class GateTest(unittest.TestCase):
    def test_40_synced_stops_and_half_in_sync(self) -> None:
        synced = [at("clean", 215, 40, t=100.0 + i) for i in range(39)]
        self.assertEqual(F.gate(F.score(synced + [at("clean", 100)] * 2)), "39 of 40 stops in sync")
        self.assertIsNone(F.gate(F.score(synced + [at("slow", 215, 300)] + [at("clean", 100)] * 2)))
        half = synced + [at("slow", 215, 300)] + [at("clean", 100)] * 40
        self.assertIsNone(F.gate(F.score(half)))
        self.assertEqual(F.gate(F.score(half + [at("clean", 100)])),
                         "out of sync: 40 of 81 stops at speed (49.4 %, under 50 %)")
        self.assertIsNone(F.gate(F.score([at("clean", 215), END])))   # the self-test's complete session


class ChecksTest(unittest.TestCase):
    def test_every_self_test_stop_in_sync_and_counted(self) -> None:
        good = played()
        self.assertEqual([n for n, ok in S.test_checks(good) if not ok], [])
        name = [n for n, _ in S.test_checks([])]
        self.assertEqual([n for n, ok in S.test_checks([]) if not ok], name)
        self.assertEqual([n for n, ok in S.test_checks([{**r, "in_sync": False} if r.get("stop") == 3 else r
                                                         for r in good]) if not ok], name)
        self.assertEqual([n for n, ok in S.test_checks([{**r, "cue_speed": 150} if r.get("stop") == 3 else r
                                                         for r in good]) if not ok], name)
        self.assertEqual([n for n, ok in S.test_checks([{**r, "synced": 2} if r.get("stop") == 3 else r
                                                         for r in good]) if not ok], name)
