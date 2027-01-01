import unittest

from coach import peekswing
from coach.peekswing import WON_NOCOUNTER


def frames(speed: float) -> dict:
    """A trace: 1 s of his path, 4 frames a second, `speed` u/s along x; his first shot at t=-0.25."""
    fs = [{"t": round(-1.0 + i * 0.25, 2), "me": [speed * i * 0.25, 0.0, 0.0, 180.0, 1.0], "killer": [0.0, 0.0, 64.0, 0.0, 0.0]}
          for i in range(5)]
    return {"frames": fs, "my_shots": [-0.25]}


def spot() -> dict:
    kf = [[-4.0 + i * 0.25, float(i), 0.0, 64.0, 0.0, 0.0] for i in range(17)]
    mf = [[-4.0 + i * 0.25, 10.0 * i, 5.0, 1.0, 90.0, 2.0] for i in range(17)]
    return {"me": {"weapon": "weapon_ak47", "pos": [0, 0, 0], "ang": [0, 0]}, "frames": kf, "me_frames": mf, "engage_t": -0.25}


class Apply(unittest.TestCase):
    def test_still_first_shot_leaves_the_spot(self):
        s = spot()
        self.assertIs(peekswing.apply(s, frames(10.0)), s)

    def test_no_shot_or_too_short_a_trace_leaves_it(self):
        s = spot()
        self.assertIs(peekswing.apply(s, frames(200.0) | {"my_shots": []}), s)
        self.assertIs(peekswing.apply(s, {"frames": frames(200.0)["frames"][:1], "my_shots": [-0.25]}), s)
        self.assertIs(peekswing.apply(s, {}), s)

    def test_moving_first_shot_starts_him_back_along_his_path(self):
        out = peekswing.apply(spot(), frames(200.0))
        self.assertEqual(out["swing"], 200.0)
        self.assertEqual(out["frames"][0][0], -1.75)  # 1.5 s before the shot
        self.assertEqual(out["me_frames"][0][0], -1.75)
        self.assertEqual(out["me"]["pos"], [10.0 * 9, 5.0, 1.0])
        self.assertEqual(out["me"]["ang"], [2.0, 90.0])
        self.assertEqual(out["me"]["weapon"], "weapon_ak47")

    def test_the_start_keeps_a_walk_before_the_killers_shot(self):
        s = spot() | {"engage_t": -1.25}  # his shot at 0.0 is 1.25 s after it: 1.5 s back is -1.5, but at most -1.75 (0.5 s walk)
        self.assertEqual(peekswing.mark(s, 0.0, 150.0)["frames"][0][0], -1.75)

    def test_too_little_path_left_leaves_it(self):
        s = spot()
        s["frames"] = s["frames"][:1]
        self.assertIs(peekswing.mark(s, 0.0, 150.0), s)
        s = spot()
        s["me_frames"] = []
        self.assertIs(peekswing.mark(s, 0.0, 150.0), s)


class Stage(unittest.TestCase):
    def test_the_last_of_two_is_a_swing_spot(self):
        a, b = spot(), spot()
        out = peekswing.stage([a, b])
        self.assertIs(out[0], a)
        self.assertEqual(out[1]["swing"], peekswing.TEST_SPEED)

    def test_one_or_none_stay(self):
        a = spot()
        self.assertEqual(peekswing.stage([a]), [a])
        self.assertEqual(peekswing.stage([]), [])
        bare = [{"label": "a"}, {"label": "b"}]  # no path
        self.assertEqual(peekswing.stage(bare), bare)


def rep(**kw):
    return {"result": "won", "won": True, "counted": True, "stop": "counter", "limit": 73.1, "swing": False, "swing_speed": None,
            "swing_hold_s": None} | kw


SW = {"swing": True, "swing_speed": 150.0, "swing_hold_s": 1.0, "start_dyaw": 10.0, "swing_hud": "SWING: tap, then click",
      "rep_gt": 5.0, "sight_gt": 6.5, "sight_dyaw": 20.0}
REFUSED = rep(result=WON_NOCOUNTER, counted=False, stop="still", **SW)
STAGED = rep(test_counter=True, **SW)


class Checks(unittest.TestCase):
    def ok(self, reps):
        return [ok for _, ok in peekswing.checks(reps)]

    def test_a_session_with_a_refusal_then_a_counter_passes(self):
        self.assertEqual(self.ok([rep(), REFUSED, STAGED, rep(result="lost", won=False, counted=False)]), [True, True, True, True])

    def test_nothing_swung_or_logged(self):
        self.assertEqual(self.ok([rep()]), [False, False, False, False])
        self.assertEqual(self.ok([]), [False, False, False, False])

    def test_logging_rules(self):
        self.assertFalse(self.ok([REFUSED, STAGED, {"result": "lost"}])[0])  # a row with no swing keys
        self.assertFalse(self.ok([REFUSED, STAGED, rep(swing="yes")])[0])
        self.assertFalse(self.ok([REFUSED, STAGED, rep(swing_speed=5.0)])[0])  # none, with a speed
        self.assertFalse(self.ok([REFUSED, STAGED, rep(swing_hold_s=1.0)])[0])
        self.assertFalse(self.ok([REFUSED, STAGED | {"swing_speed": 50.0}])[0])  # not over the limit
        self.assertFalse(self.ok([REFUSED, STAGED | {"swing_speed": True}])[0])
        self.assertFalse(self.ok([REFUSED, STAGED | {"swing_hold_s": 0.5}])[0])  # not held
        self.assertFalse(self.ok([REFUSED, STAGED | {"swing_hold_s": None}])[0])
        self.assertTrue(self.ok([REFUSED, STAGED | {"limit": None}])[0])

    def test_the_rule(self):
        self.assertFalse(self.ok([REFUSED | {"swing": False}, STAGED])[1])  # refused off a swing spot
        self.assertFalse(self.ok([REFUSED | {"counted": True}, STAGED])[1])
        self.assertFalse(self.ok([REFUSED | {"stop": "counter"}, STAGED])[1])  # refused though counter-strafed
        self.assertTrue(self.ok([REFUSED | {"test_counter": True}, STAGED])[1])  # (it sets it for the next ones)
        self.assertFalse(self.ok([REFUSED, STAGED | {"test_counter": False, "stop": "still"}])[1])  # a still win stayed "won"
        self.assertFalse(self.ok([REFUSED, STAGED, rep(counted=True, stop="still", **SW) | {"result": "won_moving"}])[1])
        self.assertTrue(self.ok([REFUSED, STAGED, rep(stop="still", result="won_moving", counted=False, **SW)])[1])

    def test_the_staged_counter(self):
        self.assertFalse(self.ok([STAGED, REFUSED])[3])  # the counter came first
        self.assertFalse(self.ok([REFUSED, STAGED | {"counted": False}])[3])
        self.assertFalse(self.ok([REFUSED, STAGED | {"test_counter": False}])[3])
        self.assertFalse(self.ok([REFUSED, rep()])[3])

    def test_the_clocks(self):
        turned = STAGED | {"start_dyaw": 134.3, "swing_hud": "Turn LEFT: 0/2", "sight_dyaw": -49.0}
        self.assertTrue(self.ok([REFUSED, turned])[2])
        self.assertTrue(self.ok([REFUSED, turned | {"start_dyaw": -45.0, "swing_hud": "Turn RIGHT: 0/2"}])[2])
        self.assertTrue(self.ok([REFUSED, STAGED | {"sight_gt": None, "sight_dyaw": None}])[2])  # he never turned to him
        for bad in ({"start_dyaw": None}, {"swing_hud": None}, {"swing_hud": "SWING: tap, then click"},
                    {"swing_hud": "Turn RIGHT: 0/2"}, {"start_dyaw": 44.0}, {"sight_gt": 5.0}, {"sight_dyaw": 134.3}):
            self.assertFalse(self.ok([REFUSED, turned | bad])[2], bad)


if __name__ == "__main__":
    unittest.main()
