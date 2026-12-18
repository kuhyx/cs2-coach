import unittest

from coach import peekgun


def rep(**kw):
    return {"swapped": False, "rearms": 0, "off_gun": None, "rearm_s": None, "counted": True} | kw


SWAP = rep(swapped=True, rearms=1, off_gun="weapon_knife", rearm_s=0.12, counted=False, test_swap=True)


class PeekGun(unittest.TestCase):
    def ok(self, reps):
        return [ok for _, ok in peekgun.checks(reps)]

    def test_swapped_and_logged(self):
        self.assertEqual(self.ok([rep(), SWAP]), [True, True])

    def test_none_swapped(self):
        self.assertEqual(self.ok([rep()]), [True, False])
        self.assertEqual(self.ok([]), [False, False])

    def test_never_back_on_the_gun(self):
        self.assertEqual(self.ok([SWAP | {"rearm_s": None}]), [True, False])

    def test_bad_rows(self):
        self.assertEqual(self.ok([SWAP | {"counted": True}])[0], False)  # a swapped win counted
        self.assertEqual(self.ok([SWAP | {"rearms": 0}])[0], False)
        self.assertEqual(self.ok([SWAP | {"off_gun": None}])[0], False)
        self.assertEqual(self.ok([rep(rearms=1)])[0], False)
        self.assertEqual(self.ok([{"result": "lost"}])[0], False)  # a build before the gun lock


if __name__ == "__main__":
    unittest.main()
