"""coach.strafeburst: the strafe drill's whole burst judged, which shot moved (plan 2026-12-19, P2)."""
from __future__ import annotations

import unittest

from coach import strafeburst as sb, strafedrill as sd


def rep(speeds: list[float], result: str = "won", stop: str = "counter", **kw) -> dict:
    moving = result == "moving"
    return {"result": result, "stop": stop, "limit": 73.1, "speed": speeds[-1] if moving else (speeds or [None])[0],
            "moving": moving if speeds else None, "shot_speeds": speeds,
            "moving_shot_n": len(speeds) if moving else None,
            "burst_moving": sum(v > 73.1 for v in speeds[1:]) if speeds else None} | kw


class BurstTest(unittest.TestCase):
    def ok(self, reps: list[dict]) -> list[bool]:
        return [good for _, good in sb.checks(reps)]

    def test_a_later_moving_shot_ends_the_rep_moving(self) -> None:
        reps = [rep([10.0, 20.0]), rep([5.0, 12.0, 95.0], "moving"), rep([], "timeout_unseen", stop=None),
                rep([120.0], "moving", "moving")]
        self.assertEqual(self.ok(reps), [True, True])
        self.assertEqual(self.ok(reps[:1] + reps[2:]), [True, False])  # no later moving shot
        self.assertEqual(self.ok([rep([5.0, 95.0], "moving", "moving")]), [True, False])  # first shot moving

    def test_the_fields_agree_with_the_speeds(self) -> None:
        good = rep([5.0, 12.0, 95.0], "moving")
        for bad in ({"burst_moving": 2}, {"moving_shot_n": 1}, {"moving_shot_n": None}, {"shot_speeds": None},
                    {"shot_speeds": [5.0, True, 95.0]}):
            self.assertEqual(self.ok([good | bad]), [False, False], bad)
        self.assertEqual(self.ok([rep([10.0], moving_shot_n=1)]), [False, False])  # a won rep names no moving shot
        self.assertFalse(self.ok([rep([], "timeout_alive", stop=None, burst_moving=0)])[0])
        self.assertFalse(self.ok([{"result": "won", "speed": 10.0}])[0])  # rows from before
        self.assertEqual(self.ok([]), [False, False])

    def test_it_counts_moving_in_the_score_never_as_a_counter(self) -> None:
        g = sd.score([rep([10.0]), rep([10.0, 95.0], "moving"), {"event": "complete", "t": 1}])
        self.assertEqual((g["moving"], g["counter"], g["moving_pct"]), (1, 1, 50.0))

    def test_in_the_strafe_selftest(self) -> None:
        names = [n for n, _ in sd.test_checks([])]
        self.assertIn(sb.LOGGED, names)
        self.assertIn(sb.LATER, names)


if __name__ == "__main__":
    unittest.main()
