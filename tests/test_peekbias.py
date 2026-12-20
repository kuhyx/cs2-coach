import re
import unittest
from pathlib import Path

from coach import peekbias

CS = (Path(__file__).resolve().parent.parent / "plugins/PeekReplay/PeekReplay.Bias.cs").read_text()


def rep(p=2.0, label="a", bias=None, **kw):
    return {"session": "s", "map": "m", "label": label, "result": "lost", "sight_gt": 1.0, "sight_dpitch": p,
            "sight_on_deg": 1.0, "head_first": None, "bias": bias} | kw


class PeekBias(unittest.TestCase):
    def test_constants_match_the_plugin(self):
        self.assertEqual(float(re.search(r"BiasShowDeg = (\d+)", CS).group(1)), peekbias.SHOW_DEG)
        self.assertEqual(int(re.search(r"BiasMinReps = (\d+)", CS).group(1)), peekbias.MIN_REPS)
        self.assertIn("Math.Atan((4.5 + 3) / dist)", CS)
        self.assertIn(f"{peekbias.ON_MIN}, {peekbias.ON_MAX})", CS)

    def test_on_deg(self):
        self.assertEqual(peekbias.on_deg(0), 2.5)
        self.assertAlmostEqual(peekbias.on_deg(300), 1.43, 2)
        self.assertEqual(peekbias.on_deg(100), 2.5)  # atan(0.075) = 4.3: clamped
        self.assertEqual(peekbias.on_deg(5000), 0.4)

    def test_counts(self):
        self.assertTrue(peekbias.counts(rep()))
        self.assertTrue(peekbias.counts(rep(head_first=True, p=1.5)))  # a head hit that was off the head
        self.assertTrue(peekbias.counts(rep(head_first=False, p=0.2)))
        self.assertFalse(peekbias.counts(rep(head_first=True, p=-0.5)))  # on the head: no bias to read
        self.assertFalse(peekbias.counts(rep(result="timeout_afk")))
        self.assertFalse(peekbias.counts(rep(p=None)))
        self.assertFalse(peekbias.counts(rep(sight_on_deg=None)))

    def test_told(self):
        self.assertEqual(peekbias.told(1.84, 3), "LOST, crosshair avg 1.8° HIGH here: aim lower")
        self.assertEqual(peekbias.told(-2.0, 5, True), "WON, body first: not counted, crosshair avg 2.0° LOW here: aim higher")
        self.assertIsNone(peekbias.told(1.8, 2))
        self.assertIsNone(peekbias.told(-0.9, 9))

    def test_running(self):
        rows = [rep(2.0), rep(4.0, "b"), rep(0.1, head_first=True), rep(3.0, result="timeout_afk"),
                rep(None, sight_gt=None, sight_on_deg=None), rep(1.0, session="t")]
        self.assertEqual(peekbias.running(rows), [[2.0, 1], [4.0, 1], [2.0, 1], [2.0, 1], [2.0, 1], [1.0, 1]])
        self.assertEqual(peekbias.running([rep(None, sight_gt=None, sight_on_deg=None)]), [None])

    def ok(self, rows):
        return [ok for _, ok in peekbias.checks(rows)]

    def test_checks_pass(self):
        rows = [rep(2.0, bias=[2.0, 1]), rep(3.1, bias=[2.5, 2]), rep(None, "b", sight_gt=None, sight_on_deg=None),
                rep(0.0, bias=[1.7, 3], head_first=True, sight_on_deg=0.4)]
        rows[3]["bias"] = [2.5, 2]
        self.assertEqual(self.ok(rows), [True, True])
        rows[1]["bias"] = [2.56, 2]  # the plugin rounds to 0.1
        self.assertEqual(self.ok(rows), [True, True])

    def test_checks_fail(self):
        self.assertEqual(self.ok([]), [False, False])
        self.assertFalse(self.ok([rep(sight_on_deg=None, sight_gt=1.0)])[0])  # a sight, no on_deg
        self.assertFalse(self.ok([rep(sight_on_deg=3.0, bias=[2.0, 1])])[0])  # out of range
        self.assertFalse(self.ok([rep(sight_gt=None, bias=[2.0, 1])])[0])  # on_deg without a sight
        self.assertFalse(self.ok([rep(bias=[2.0, 1]), {"result": "lost", "sight_gt": 1.0}])[0])  # not logged
        self.assertFalse(self.ok([rep(None, sight_gt=None, sight_on_deg=None)])[0])  # none sighted
        for bad in ([2.0, 2], [2.5, 1], None, "x", [2.0], [2.0, None]):
            self.assertFalse(self.ok([rep(bias=bad)])[1], bad)
        self.assertFalse(self.ok([rep(bias=[2.0, 1], sight_gt=None, sight_dpitch=None, sight_on_deg=None)])[1])  # a bias from nothing


if __name__ == "__main__":
    unittest.main()
