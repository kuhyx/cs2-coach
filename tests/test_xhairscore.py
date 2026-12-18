"""The xhair gate (picks 1797509004-4, 1797509079-1/3/4) and the spot weights."""
from __future__ import annotations

import unittest

from coach import xhairreplay as xr
from coach import xhairscore as xs


def rep(spot: int, won: bool = True, off: float = 2.0, **kw: object) -> dict:
    return {"t": 1.0, "spot": spot, "label": f"s{spot}", "result": "won" if won else "lost", "won": won,
            "hits": 1, "head_hits": 1, "off_deg": off, "height_off": -1.0, "side_off": 1.0, "run_len": 5} | kw


class GateTest(unittest.TestCase):
    def test_gate_needs_every_spot_and_the_median(self) -> None:
        good = [rep(1 + i % 4) for i in range(10)] + [rep(1 + i % 4, test=1 + i // 4, test_rep=1 + i % 4, test_len=4) for i in range(10)]
        g = xs.score(good)  # 2 whole test laps of 4, the third cut short; the training runs don't count
        self.assertEqual((g["clean_runs"], g["test_laps"], g["clean_laps"], g["gate_runs"], g["spots_ok"], g["deg_ok"]),
                         (4, 3, 2, 2, True, True))
        weak = good + [rep(5, won=False, result="timeout_noshot")] * 6
        g = xs.score(weak)
        self.assertEqual((g["gate_runs"], g["spots_ok"], g["fails"]), (0, False, {"timeout_noshot": 6}))
        self.assertEqual(xs.score(good[:10])["gate_runs"], 0)  # too few reps for the median
        self.assertIsNone(xs.score([])["gate_runs"])

    def test_start_visible_out_of_the_median_and_angle_not_clean(self) -> None:
        g = xs.score([rep(1, off=17.6, start_visible=True)] + [rep(2, off=1.0)] * 5)
        self.assertEqual(g["xhair_deg"], 1.0)
        self.assertFalse(xs.clean(rep(1, side_off=20.0)))
        self.assertFalse(xs.height_kept(rep(1, result="angle")))
        self.assertEqual(xs.score([rep(1, run_len=7)] * 7)["runs"], 1)
        self.assertEqual(xs.spots([rep(1, trigger_s=0.2), rep(1, trigger_s=0.4, height_off=-5.0)])["1"]["bias"], -3.0)

    def test_height_kept_by_the_logged_band(self) -> None:
        # the plugin's band (Aim.Band): 1 degree at range, a sniper's reaching 24 u lower
        self.assertTrue(xs.height_kept(rep(1, height_off=-30.0, tol_lo=-36.0, tol_hi=12.0)))
        self.assertTrue(xs.height_kept(rep(1, height_off=30.0, tol_lo=-38.3, tol_hi=38.3)))
        self.assertFalse(xs.height_kept(rep(1, height_off=13.0, tol_lo=-36.0, tol_hi=12.0)))
        self.assertFalse(xs.height_kept(rep(1, height_off=-30.0)))  # a row from before: 12 u flat
        self.assertTrue(xs.height_kept(rep(1, height_off=-11.0, tol_lo=None, tol_hi=None)))

    def test_band_matches_the_plugin(self) -> None:
        src = (xr.ROOT / "plugins" / "XhairReplay" / "Model.cs").read_text()
        for line in ("public const float TolDeg = 1f;", "public const float SniperLowU = 24f;",
                     "public const float OutS = 0.15f;", 'weapon is "weapon_awp" or "weapon_ssg08"'):
            self.assertIn(line, src)
        self.assertIn('public float HeightTol { get; set; } = 12f;', src)
        self.assertEqual(xs.HEIGHT_TOL, 12.0)

    def test_flick_reps_out_of_the_spot_check(self) -> None:
        good = [rep(1 + i % 4) for i in range(20)]
        flicks = [rep(1, won=False, result="height", kind="flick", start_visible=True, start_off=47.3)] * 6
        g = xs.score(good + flicks + [rep(5, won=False, kind="flick", start_visible=True)] * 3)
        self.assertEqual((g["spots_ok"], g["spots"]["1"]["last_pct"], g["spots"]["5"]["last_pct"]), (True, 100.0, None))
        self.assertEqual((g["spots"]["1"]["reps"], g["seen"]), (11, 20))
        self.assertFalse(xs.score(good + [rep(1, won=False, result="height", kind="height")] * 6)["spots_ok"])


class WeighTest(unittest.TestCase):
    def test_recent_and_retired(self) -> None:
        ss = [{"label": "s1", "match_deg": 10.0}, {"label": "s2", "match_deg": 5.0}]
        rows = [rep(1, match_deg=10.0, _date="2026-12-17")] * 5 + [rep(2, won=False, match_deg=5.0, _date="2026-12-16")] * 12
        out = xr.weigh(ss, rows, "2026-12-17")
        self.assertEqual((out[0]["retired"], out[0]["recent"]), (True, [True] * 5))
        self.assertEqual((out[1]["retired"], len(out[1]["recent"])), (False, 10))


if __name__ == "__main__":
    unittest.main()
