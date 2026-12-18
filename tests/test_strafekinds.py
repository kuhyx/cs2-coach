"""coach.strafekinds: the strafe drill's A-D and W reps, scored apart (review 1797522606-5)."""
from __future__ import annotations

import unittest

from coach import strafedrill as sd, strafekinds as sk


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
    def test_a_w_rep_with_an_s_tap_at_a_far_spot_beside_a_d_reps(self) -> None:
        w = rep("w", "counter", taps=1, dist=871)
        bad = lambda rs: not sk.checks(rs)[0][1]
        self.assertFalse(bad([rep(None, "counter"), w]))
        self.assertTrue(bad([rep("ad", "counter")]))  # no W rep
        self.assertTrue(bad([w]))  # no A-D rep
        self.assertTrue(bad([rep("ad", "counter"), w | {"taps": 0}]))  # no S tap read
        self.assertTrue(bad([rep("ad", "counter"), w | {"stop": None}]))  # no first shot
        self.assertTrue(bad([rep("ad", "counter"), w, w | {"dist": 264}]))  # a W rep too close
        self.assertIn(sk.checks([])[0][0], [n for n, _ in sd.test_checks([])])


if __name__ == "__main__":
    unittest.main()
