import unittest
from unittest import mock

from coach import firststop, peekburst, peekcounter, peeknear, peekrecent, peekvoid
from coach.peekburst import MOVED_BURST


def rep(**kw):
    r = {"result": "lost", "won": False, "counted": False, "shots": 3, "limit": 80.0,
         "shot_speeds": [15.0, 20.0, 30.0], "burst_moving": 0, "max_burst_speed": 30.0} | kw
    v = r["shot_speeds"] or []
    return {"moving_shots": r["burst_moving"], "first_moving_shot_n": next((i + 1 for i, x in enumerate(v[1:], 1) if x > 80.0), None)} | r


MOVED = rep(result=MOVED_BURST, shot_speeds=[15.0, 120.0, 140.0], burst_moving=2, max_burst_speed=140.0)
BODY = rep(result=MOVED_BURST, won=True, head_first=False, shot_speeds=[10.0, 90.0, 95.0], burst_moving=2,
           max_burst_speed=95.0, test_burst=True)
HEAD = rep(result=peekburst.WON_FOLLOWUP, won=True, head_first=True, shot_speeds=[10.0, 90.0, 95.0], burst_moving=2,
           max_burst_speed=95.0, moving_shots=2, first_moving_shot_n=2)  # head first, moved: not counted, not judged


class PeekBurst(unittest.TestCase):
    def ok(self, reps):
        return [ok for _, ok in peekburst.checks(reps)]

    def test_rule_logged_and_staged(self):
        one = rep(result="lost", shots=1, shot_speeds=[200.0], max_burst_speed=None)
        self.assertEqual(self.ok([rep(), MOVED, BODY, HEAD, one, {"result": "timeout_afk", "shots": 0}]), [True, True, True])
        self.assertEqual(self.ok([rep(), MOVED]), [True, True, False])
        self.assertEqual(self.ok([]), [False, False, False])

    def test_bad_rows(self):
        self.assertFalse(self.ok([rep(shot_speeds=None)])[0])
        self.assertFalse(self.ok([rep(shot_speeds=[1.0, 2.0])])[0])  # not one per shot
        self.assertFalse(self.ok([rep(shot_speeds=[1.0, True, 2.0])])[0])
        self.assertFalse(self.ok([rep(burst_moving=1)])[0])
        self.assertFalse(self.ok([rep(moving_shots=1)])[0])
        self.assertFalse(self.ok([rep(first_moving_shot_n=2)])[0])
        self.assertFalse(self.ok([rep(max_burst_speed=99.0)])[0])
        self.assertFalse(self.ok([rep(shots=1, shot_speeds=[1.0])])[0])  # one shot: no burst speed
        self.assertFalse(self.ok([MOVED | {"result": "lost"}])[1])  # moved, still "lost"
        self.assertFalse(self.ok([rep(result=MOVED_BURST)])[1])  # still, told moved
        self.assertFalse(self.ok([BODY | {"counted": True}])[1])
        self.assertFalse(self.ok([HEAD | {"result": MOVED_BURST, "counted": False}, rep()])[1])  # a head-first win
        self.assertFalse(self.ok([BODY | {"counted": True}])[2])

    def test_won_followup(self):
        one = rep(result=peekburst.WON_FOLLOWUP, won=True, head_first=True, shot_speeds=[10.0, 90.0, 20.0], burst_moving=1,
                  max_burst_speed=90.0)
        self.assertEqual(one["first_moving_shot_n"], 2)
        self.assertEqual(self.ok([MOVED, BODY, HEAD, one])[:2], [True, True])
        win = rep(result="won", won=True, head_first=True, counted=True)
        self.assertEqual(self.ok([MOVED, BODY, win])[:2], [True, True])
        self.assertFalse(self.ok([MOVED, BODY, one | {"result": "won"}])[1])  # moved, still a plain win
        self.assertFalse(self.ok([MOVED, BODY, win | {"moving_shots": 1}])[1])
        self.assertFalse(self.ok([MOVED, BODY, one | {"moving_shots": 0}])[1])  # still, told moved
        self.assertFalse(self.ok([MOVED, BODY, one | {"counted": True}])[1])
        self.assertFalse(self.ok([MOVED, BODY, one | {"won": False}])[1])

    def test_score_share(self):
        rows = [rep(t=1), rep(t=2, moving_shots=1), rep(t=3, moving_shots=3), {"result": "won", "t": 4}, {"event": "timeup"}]
        g = {"reps": 4, "ended": "timeup", "moving_pct": None}
        with mock.patch.object(peekburst.peekfollow, "score", return_value=g) as f:
            self.assertEqual(peekburst.score(rows), {**g, "burst_moving_pct": 66.7, "sight_avg": {}, **peekcounter.of({}),
                                                     "trigger_median_s": {}, "head_first_won": 0, "hint_wins": 0, "head_first_won_pct": 0.0, "under_floor": [],
                                                     "near_stop_n": 0, "near_stop_pct": None, "first_side": None})
            self.assertEqual(peekburst.score(rows, [(1.0, 2.0)], 0.0)["burst_moving_pct"], 50.0)
            self.assertIsNone(peekburst.score([{"event": "timeup"}])["burst_moving_pct"])
        f.assert_called_with([{"event": "timeup"}], None, 5.0)

    def test_selftest_adds_to_peekrecent(self):
        rows = [MOVED, BODY, {"event": "timeup"}]
        with mock.patch.object(peekrecent, "checks", return_value=[("own", True)]) as c:
            self.assertEqual([n for n, _ in peekburst.selftest(rows)], ["own", peekburst.LOGGED, peekburst.RULE, peekburst.STAGED, peeknear.LOGGED, firststop.RULE, peekvoid.VOIDED, peekvoid.AGAIN])
            self.assertEqual([n for n, _ in peekburst.selftest(rows, more_maps=True)], ["own", peekburst.LOGGED, peekburst.RULE, peeknear.LOGGED, firststop.RULE])
        c.assert_called_with(rows, more_maps=True)


if __name__ == "__main__":
    unittest.main()
