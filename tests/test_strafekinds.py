"""coach.strafekinds: the strafe drill's A-D and W reps, scored apart (review 1797522606-5)."""
from __future__ import annotations

import unittest
from unittest import mock

from coach import gui_data, strafedrill as sd, strafekinds as sk


def rep(kind: str | None, stop: str, moving: bool | None = False, **kw) -> dict:
    r = {"result": "won", "stop": stop, "moving": moving, "speed": 10.0} | kw
    return r | ({"kind": kind} if kind else {})


class SplitTest(unittest.TestCase):
    def test_counter_rates_apart_and_together(self) -> None:
        rs = [rep(None, "counter"), rep("ad", "release"), rep("ad", "counter"), rep("ad", "counter"),  # rows from before: A-D
              rep("w", "counter"), rep("w", "release"), rep("w", "moving", True, speed=150.0)]
        g = sd.score(rs + [{"event": "complete", "t": 1}])
        self.assertEqual((g["counter_ad_pct"], g["counter_ws_pct"], g["forward_reps"]), (75.0, 33.3, 3))
        self.assertEqual(g["counter"], 4)  # both kinds in the one counter_pct

    def test_none_while_too_few_or_no_w_reps(self) -> None:
        g = sd.score([rep("ad", "counter")])
        self.assertEqual((g["counter_ad_pct"], g["counter_ws_pct"], g["forward_reps"]), (None, None, 0))
        self.assertEqual(sk.split([rep("ad", "counter")], True), {"forward_reps": 0, "counter_ad_pct": 100.0, "counter_ws_pct": None})

    def test_a_moving_counter_is_no_counter(self) -> None:
        self.assertEqual(sk.split([rep("w", "counter", True)], True)["counter_ws_pct"], 0.0)


class CheckTest(unittest.TestCase):
    def test_a_w_rep_with_an_s_tap_at_a_far_spot_after_a_d_reps(self) -> None:
        w = rep("w", "counter", taps=1, dist=871)
        bad = lambda rs: not sk.checks(rs)[0][1]
        self.assertFalse(bad([rep(None, "counter"), w]))
        self.assertTrue(bad([rep("ad", "counter")]))  # no W rep
        self.assertTrue(bad([w]))  # no A-D rep
        self.assertTrue(bad([rep("ad", "counter"), w | {"taps": 0}]))  # no S tap read
        self.assertTrue(bad([rep("ad", "counter"), w | {"stop": None}]))  # no first shot
        self.assertTrue(bad([rep("ad", "counter"), w, w | {"dist": 264}]))  # a W rep too close
        self.assertTrue(bad([rep("ad", "counter"), w, rep("ad", "counter")]))  # an A-D rep after the W block began
        self.assertIn(sk.checks([])[0][0], [n for n, _ in sd.test_checks([])])



class UnlockedTest(unittest.TestCase):
    def test_w_block_once_the_a_d_gate_passed(self) -> None:
        day = lambda d, v: {"drill": "strafe", "date": d, "value": v}
        for sessions, want in (([day("2026-12-01", 70), day("2026-12-02", 65), day("2026-12-03", 61)], True),
                               ([day("2026-12-01", 70), day("2026-12-02", 40), day("2026-12-03", 61)], False), ([], False)):
            with mock.patch.object(gui_data, "load_tracker", lambda: {"sessions": sessions, "settings": {}}):
                self.assertEqual(sk.unlocked(), want)


if __name__ == "__main__":
    unittest.main()
