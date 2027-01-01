import re
import unittest
from pathlib import Path

from coach import peekatother, peekfirstoff as f

SRC = Path(__file__).resolve().parent.parent / "plugins/PeekReplay/PeekReplay.FirstOff.cs"
CS = SRC.read_text()


def rep(off=(9.0, 4.0), avg=None, label="a", **kw):
    return {"session": "s", "map": "m", "label": label, "result": "lost", "shots": 3, "first_dist": 1400.0,
            "first_off": list(off) if off else None, "first_avg": avg} | kw


class PeekFirstOff(unittest.TestCase):
    def test_constants_match_the_plugin(self):
        self.assertEqual(float(re.search(r"FirstOffLong = (\d+)", CS).group(1)), f.LONG_U)
        for word in f.WORDS.values():
            self.assertIn(word, CS)
        self.assertIn("first bullet {Math.Abs(o[0]):0} u {(o[0] >= 0 ? \"HIGH\" : \"LOW\")}, {Math.Abs(o[1]):0} u {(o[1] >= 0 ? \"LEFT\" : \"RIGHT\")}", CS)

    def test_told(self):
        self.assertEqual(f.told([9.2, 4.0], "lost", 0), "LOST, first bullet 9 u HIGH, 4 u LEFT")
        self.assertEqual(f.told([-9.6, -3.0], "spray_miss", 0), "BURST MISSED, first bullet 10 u LOW, 3 u RIGHT")
        self.assertEqual(f.told([0.0, 1.0], "timeout_missed", 0), "TIME, first bullet 0 u HIGH, 1 u LEFT")
        self.assertIsNone(f.told([9.0, 4.0], "lost", 1))  # a hit: the first bullet need not be the miss
        self.assertIsNone(f.told([9.0, 4.0], "won", 0))
        self.assertIsNone(f.told(None, "lost", 0))

    def test_running(self):
        rows = [rep((10, 2)), rep((20, 4)), rep(None), rep((6, 6), label="b"), rep((0, 0), session="t")]
        self.assertEqual(f.running(rows), [[10, 2, 1], [15, 3, 2], None, [6, 6, 1], [0, 0, 1]])

    def test_bigger(self):
        def ok(off, text):
            return f.bigger(rep(off, hud_result=text))
        self.assertTrue(ok((-0.2, -12.8), "RIGHT 13"))  # review 1798832836: the screen said "LOW 0"
        self.assertFalse(ok((-0.2, -12.8), "LOW 0"))
        self.assertTrue(ok((9.0, 4.0), "HIGH 9"))
        self.assertFalse(ok((9.0, 4.0), "LEFT 4"))
        self.assertTrue(ok((-3.0, 8.0), "LEFT 8"))
        self.assertTrue(ok((-8.0, 3.0), "LOW 8"))
        self.assertTrue(ok((5.0, 5.0), "HIGH 5"))
        self.assertTrue(ok((5.0, 5.0), "LEFT 5"))
        self.assertFalse(ok((9.0, 4.0), "HIGH 7"))
        self.assertFalse(ok(None, "HIGH 7"))
        self.assertFalse(ok((0.2, 0.1), "HIGH 0"))
        for other in ("LOST 0/2", "HIGH 5.0°", "LEFT 9°", None):  # not the first bullet's number
            self.assertTrue(ok((0.2, 0.1), other))
        out = f.checks([rep((-0.2, -12.8), [-0.2, -12.8, 1], hud_result="LOW 0")])
        self.assertEqual(out[2], (f.BIGGER, False))
        self.assertIn('FirstOffWord(told) is { } miss) return miss;', SRC.with_name("PeekReplay.Big.cs").read_text())

    def ok(self, rows, limit=0.0):
        out = f.checks(rows, limit)
        self.assertEqual(out[3][0], peekatother.CHECK)  # a shot at the other enemy (coach.peekatother)
        return [ok for _, ok in out[:2]]

    def test_checks_pass(self):
        rows = [rep((10, 2), [10, 2, 1]), rep((20, 4), [15.04, 3, 2]), rep(None, shots=0, first_dist=None),
                rep(None, first_dist=500.0, result="timeout_afk")]
        self.assertEqual(self.ok(rows), [True, True])
        near = [rep((10, 2), [10, 2, 1]), rep(None, first_dist=500.0)]
        self.assertEqual(self.ok(near, 1200.0), [True, True])
        # wrong_target ends on the shot, before its bullet_impact: no trace to ask for
        wrong = [rep((10, 2), [10, 2, 1]), rep(None, result="wrong_target", shots=1, first_target="other")]
        self.assertEqual(self.ok(wrong), [True, True])

    def test_checks_fail(self):
        self.assertEqual(self.ok([]), [False, False])
        self.assertFalse(self.ok([rep((10, 2), [10, 2, 1]), rep(None, first_dist=None)])[0])  # a shot, no distance
        self.assertFalse(self.ok([rep(None, shots=0, first_dist=900.0)])[0])  # a distance without a shot
        self.assertFalse(self.ok([rep(None, shots=0, first_dist=None, first_off=[1, 2])])[0])
        self.assertFalse(self.ok([rep((10, 2), [10, 2, 1], first_dist=5.0)])[0])  # off by more than the range
        self.assertFalse(self.ok([rep((10, 2), [10, 2, 1], first_off=[1])])[0])
        self.assertFalse(self.ok([rep(None, first_dist=900.0)], 1200.0)[0])  # no trace anywhere
        self.assertFalse(self.ok([rep((10, 2), [10, 2, 1]), rep((1, 1), [1, 1, 1], first_dist=900.0)], 1200.0)[0])  # near: traced
        self.assertFalse(self.ok([rep((10, 2), [10, 2, 1]), rep(None, first_dist=2000.0)], 1200.0)[0])  # far: not traced
        for bad in ([10, 2, 2], [11, 2, 1], None, "x", [10, 2], [10, 2, None], [10, 3, 1]):
            self.assertFalse(self.ok([rep((10, 2), bad)])[1], bad)
        self.assertFalse(self.ok([rep((10, 2), [10, 2, 1]), rep(None, result="wrong_target", first_dist=None)])[0])
        self.assertFalse(self.ok([rep(None, avg=[1, 1, 1])])[1])  # a mean from nothing


if __name__ == "__main__":
    unittest.main()
