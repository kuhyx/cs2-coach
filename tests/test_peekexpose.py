import unittest

from coach import peekexpose
from coach.peekexpose import WON_EXPOSED


def rep(**kw):
    return {"result": "won", "won": True, "counted": True, "killer_weapon": "weapon_ak47", "exposed_s": None} | kw


AWP = rep(killer_weapon="weapon_awp", exposed_s=0.9)
LONG = rep(killer_weapon="weapon_ssg08", exposed_s=2.3, result=WON_EXPOSED, counted=False)
STAGED = rep(exposed_s=0.3, result=WON_EXPOSED, counted=False, test_expose=True)


class PeekExpose(unittest.TestCase):
    def ok(self, reps):
        return [ok for _, ok in peekexpose.checks(reps)]

    def test_rule_logged_and_staged(self):
        self.assertEqual(self.ok([rep(), AWP, LONG, STAGED, rep(result="lost", won=False, counted=False)]), [True, True, True])
        self.assertEqual(self.ok([rep(result="won_moving", killer_weapon="weapon_awp", exposed_s=3.0, counted=False)]),
                         [True, False, False])  # a moving win stays won_moving: no win left to check

    def test_none_staged(self):
        self.assertEqual(self.ok([rep(), AWP]), [True, True, False])
        self.assertEqual(self.ok([]), [False, False, False])
        self.assertEqual(self.ok([STAGED | {"result": "won", "exposed_s": 0.0, "counted": False}]), [True, True, False])

    def test_bad_rows(self):
        self.assertEqual(self.ok([AWP | {"exposed_s": None}])[0], False)  # an AWP spot not timed
        self.assertEqual(self.ok([rep(exposed_s=0.5)])[0], False)  # timed on a rifle spot
        self.assertEqual(self.ok([AWP | {"exposed_s": -1}])[0], False)
        self.assertEqual(self.ok([AWP | {"exposed_s": 1.5}])[1], False)  # long in view, still "won"
        self.assertEqual(self.ok([LONG | {"exposed_s": 1.0}])[1], False)  # short, told exposed
        self.assertEqual(self.ok([LONG | {"counted": True}])[1], False)  # an exposed win counted
        self.assertEqual(self.ok([STAGED | {"counted": True}])[2], False)
        self.assertEqual(self.ok([{"result": "lost"}])[0], False)  # no exposed_s key


if __name__ == "__main__":
    unittest.main()
