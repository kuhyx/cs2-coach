import re
import unittest
from pathlib import Path

from coach import peekaim

PLUGIN = Path(__file__).resolve().parent.parent / "plugins/PeekReplay"
CS = (PLUGIN / "PeekReplay.Aim.cs").read_text()


def rep(p=-3.0, vals=(), aim=None, hud=None, **kw):
    return {"session": "s", "map": "m", "label": "a", "result": "won", "sight_dpitch": p, "aim_vals": list(vals),
            "aim": aim, "aim_hud": hud} | kw


class PeekAim(unittest.TestCase):
    def test_constants_match_the_plugin(self):
        self.assertEqual(int(re.search(r"AimReps = (\d+)", CS)[1]), peekaim.REPS)
        self.assertEqual(float(re.search(r"AimOnDeg = (\d+)", CS)[1]), peekaim.ON_DEG)
        self.assertEqual(float(re.search(r"AimOffDeg = (\d+)", CS)[1]), peekaim.OFF_DEG)

    def test_the_sentence_takes_the_place_of_stop_head(self):
        big = (PLUGIN / "PeekReplay.Big.cs").read_text()
        self.assertIn('CheckHud() ?? (SwingRep ? FirstHud() : null) ?? SwingHud() ?? AimHud() ?? FirstHud() ?? $"Stop, head: {_progress!.Heads}"', big)

    def test_his_spots(self):
        """Review 1797866339's rows: Catwalk low, Upper Tunnel high."""
        self.assertEqual(peekaim.told([-4.6, -1.8, -1.8, -4.4, -6.0, -2.8, -5.9, -4.4, -3.0]), "AIM HIGHER 4°")
        self.assertEqual(peekaim.told([3.1, 3.0, 3.7, 7.1, 0.9, 2.5, 4.1, 2.9, 2.6, 2.9, 5.1, 3.3]), "AIM LOWER 4°")

    def test_on_and_off(self):
        self.assertIsNone(peekaim.told([]))
        self.assertIsNone(peekaim.told([5.0, 5.0]))
        self.assertIsNone(peekaim.told([1.9, 1.9, 1.9]))
        self.assertEqual(peekaim.told([2.0, 2.0, 2.0]), "AIM LOWER 2°")
        self.assertEqual(peekaim.told([-2.5, -2.5, -2.5]), "AIM HIGHER 3°")
        self.assertIsNone(peekaim.told([-8.9, 1.0, 0.0]))  # one outlier, not one direction
        self.assertEqual(peekaim.told([3.0, 3.0, 3.0, 0.0]), "AIM LOWER 2°")  # stays on from 1°
        self.assertIsNone(peekaim.told([3.0, 3.0, 3.0, 0.0, -0.1]))  # under 1°
        self.assertIsNone(peekaim.told([3.0, 3.0, 3.0, -9.0]))  # the other side, mixed
        self.assertEqual(peekaim.told([3.0, 3.0, 3.0, -3.0, -3.0, -3.0]), "AIM HIGHER 3°")

    def test_checks_pass(self):
        rows = [rep(), rep(vals=[-3.0]), rep(vals=[-3.0, -3.0]),
                rep(vals=[-3.0] * 3, aim=-3, hud="AIM HIGHER 3°", result="timeout_afk"),
                rep(vals=[-3.0] * 3, aim=-3, p=None), rep(vals=[-3.0] * 3, aim=-3), {"event": "end"}]
        self.assertTrue(all(ok for _, ok in peekaim.checks(rows)))

    def test_checks_fail(self):
        def ok(rows):
            return [v for _, v in peekaim.checks(rows)]
        self.assertEqual(ok([]), [False, False])
        self.assertEqual(ok([{"result": "won"}]), [False, False])
        self.assertEqual(ok([rep(vals=[-3.0] * 3)]), [False, True])  # nothing said
        self.assertEqual(ok([rep(vals=[-3.0] * 3, aim=-2)]), [False, True])  # wrong degrees
        self.assertEqual(ok([rep(vals=[-3.0] * 3, aim=-3, hud="AIM LOWER 3°")]), [False, True])
        self.assertEqual(ok([rep(), rep()]), [True, False])  # the first rep's height not carried


if __name__ == "__main__":
    unittest.main()
