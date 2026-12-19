import unittest

from coach import peekmiss
from coach.peekmiss import STAYED


def rep(**kw):
    return {"result": "lost", "won": False, "counted": False, "weapon": "weapon_ak47", "my_hits": 1, "miss_to_cover_s": None} | kw


AWP = rep(weapon="weapon_awp", result="won", won=True, counted=True, miss_to_cover_s=0.42)  # missed, hid, re-peeked
HELD = rep(weapon="weapon_ssg08", result=STAYED, my_hits=0)
STAGED = rep(result=STAYED, my_hits=0, test_miss=True)


class PeekMiss(unittest.TestCase):
    def ok(self, reps):
        return [ok for _, ok in peekmiss.checks(reps)]

    def test_rule_logged_and_staged(self):
        self.assertEqual(self.ok([rep(), AWP, HELD, STAGED, rep(test_miss=True, miss_to_cover_s=0.0)]), [True, True, True])
        self.assertEqual(self.ok([rep(), AWP, HELD]), [True, True, False])
        self.assertEqual(self.ok([]), [False, False, False])
        self.assertEqual(peekmiss.MANY, (peekmiss.RULE, peekmiss.STAGED))

    def test_bad_rows(self):
        self.assertFalse(self.ok([{"result": "lost"}])[0])  # no miss_to_cover_s key
        self.assertFalse(self.ok([rep(miss_to_cover_s=0.5)])[0])  # a cover on a rifle spot
        self.assertFalse(self.ok([AWP | {"miss_to_cover_s": -0.1}])[0])
        self.assertFalse(self.ok([AWP | {"miss_to_cover_s": True}])[0])
        self.assertFalse(self.ok([rep(result=STAYED)])[1])  # a rifle spot told stayed
        self.assertFalse(self.ok([HELD | {"counted": True}])[1])
        self.assertFalse(self.ok([HELD | {"won": True}])[1])
        self.assertFalse(self.ok([STAGED | {"my_hits": 1}])[2])  # a hit told on the staged rep
        self.assertFalse(self.ok([STAGED | {"result": "lost"}])[2])


if __name__ == "__main__":
    unittest.main()
