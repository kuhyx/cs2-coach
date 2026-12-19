"""The crosshair buckets in u at his range (coach.duelmath.miss, coach.roundguide.aim / aim_q)."""
from __future__ import annotations

import unittest

from coach import duelmath as D
from coach import roundguide as R


def at(dist: float, yaw: float = 0.0, pitch: float = 0.0) -> dict:
    """Him at the origin looking `yaw`/`pitch` (pitch above 0: down), the killer `dist` u ahead (+x)."""
    return {"me": [0, 0, 0, yaw, pitch], "killer": [dist, 0, 0, 180, 0]}


class MissTest(unittest.TestCase):
    def test_units_grow_with_range(self) -> None:
        near, far = D.miss(at(200, yaw=4.2)), D.miss(at(2089, yaw=4.2))
        self.assertEqual((near["u"], near["dist"], near["deg"]), (14.6, 200, 4.2))
        self.assertEqual(far["u"], 153.0)  # the same 4.2°: a body width off at 200 u, the wrong angle far
        self.assertEqual((R.aim(near["u"]), R.aim(far["u"])), (1, 2))

    def test_which_way(self) -> None:
        m = D.miss(at(421, yaw=0.3, pitch=0.6))  # a little left of him and low: the neck
        self.assertEqual((m["u"], m["up"], m["right"]), (4.9, -4.4, -2.2))
        self.assertEqual(R.aim(m["u"]), 1)
        self.assertEqual((D.miss(at(421, yaw=-0.3, pitch=-0.6))["up"], D.miss(at(421, yaw=-0.3))["right"]), (4.4, 2.2))

    def test_past_ninety_degrees(self) -> None:
        self.assertEqual(D.miss(at(500, yaw=164))["u"], 500.0)  # behind him: his whole range off

    def test_buckets(self) -> None:
        self.assertEqual([R.aim(u) for u in (0, 3.9, 4, 29.9, 30, 700)], [0, 0, 1, 1, 2, 2])


class QuestionTest(unittest.TestCase):
    def test_why_and_hint(self) -> None:
        facts: dict = {}
        q = R.aim_q(D.miss(at(421, yaw=0.3, pitch=0.6)), facts, "Q?", "him", "At his first bullet", 1)
        self.assertEqual((q["answer"], q["why"], q["jump"]), (1, "5 u at 421 u, 0.7° off him", 1))
        self.assertEqual(q["options"], ["On him", "Close: a small flick", "Far off: the wrong angle"])
        self.assertTrue(q["hint"].startswith("At his first bullet your crosshair was 5 u from his head, 4 u low, 2 u left,"
                                             " 421 u away (0.7°; on him: under 4 u"))
        self.assertEqual(facts, {"aim_off": 0.7, "aim_u": 4.9, "aim_dist": 421})
        q = R.aim_q(D.miss(at(421, yaw=-0.3, pitch=-0.6)), {}, "Q?", "his killer", "Pause:", 1)
        self.assertIn("from his killer's head, 4 u high, 2 u right,", q["hint"])
        self.assertEqual(q["options"][0], "On his killer")
        q = R.aim_q(D.miss(at(441, yaw=17.8)), {}, "Q?", "him", "At his first bullet", 1)
        self.assertEqual((q["answer"], q["why"]), (2, "135 u at 441 u, 17.8° off him"))
        self.assertIn("135 u from his head, 441 u away", q["hint"])  # a whole angle off: no which way


if __name__ == "__main__":
    unittest.main()
