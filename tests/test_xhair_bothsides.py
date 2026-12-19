"""An angle spot is won only when both its ways in are (idea 1797710123230-0): coach.xhairside.spot_sides
and the spot check / gate of coach.xhairscore."""
from __future__ import annotations

import unittest

from coach import xhairscore as xs
from coach import xhairside


def rep(spot: int, won: bool = True, **kw: object) -> dict:
    return {"t": 1.0, "spot": spot, "label": f"s{spot}", "result": "won" if won else "lost", "won": won,
            "hits": 1, "head_hits": 1, "off_deg": 1.0, "height_off": -1.0, "side_off": 1.0, "run_len": 5} | kw


def lap(i: int) -> list[dict]:
    return [rep(1 + j, test=i, test_rep=1 + j, test_len=4) for j in range(4)]


class SpotSidesTest(unittest.TestCase):
    def test_no_from_rows_no_sides(self) -> None:
        self.assertIsNone(xhairside.spot_sides([rep(1)]))

    def test_each_side_over_its_last_four(self) -> None:
        rs = [rep(1, won=False, **{"from": "decoy"})] * 3 + [rep(1, **{"from": "decoy"})] * 2 + [rep(1, **{"from": "killer"})]
        got = xhairside.spot_sides(rs)
        self.assertEqual(got["decoy"], {"last": 4, "pct": 50.0})  # the oldest loss has dropped out
        self.assertEqual((got["killer"], got["need"], got["ok"]), ({"last": 1, "pct": 100.0}, ["killer", "decoy"], True))
        self.assertFalse(xhairside.spot_sides(rs[:4] + rs[5:])["ok"])  # decoy 1 of 4

    def test_a_side_not_played_is_not_won(self) -> None:
        got = xhairside.spot_sides([rep(1, **{"from": "killer"})] * 6)
        self.assertEqual((got["decoy"]["pct"], got["ok"]), (None, False))

    def test_a_decoy_that_never_fit_holds_only_the_killer(self) -> None:
        rs = [rep(1, **{"from": "killer", "from_fit": False})] * 2 + [rep(1, **{"from": "killer"})]
        got = xhairside.spot_sides(rs)
        self.assertEqual((got["need"], got["ok"]), (["killer"], True))
        rs.append(rep(1, won=False, **{"from": "decoy"}))  # it fit once: both again
        self.assertEqual((xhairside.spot_sides(rs)["need"], xhairside.spot_sides(rs)["ok"]), (["killer", "decoy"], False))


class GateTest(unittest.TestCase):
    def test_the_gate_needs_both_sides_of_an_angle_spot(self) -> None:
        base = [rep(1 + i % 4) for i in range(12)] + [r for i in (1, 2, 3) for r in lap(i)]
        g = xs.score(base)
        self.assertEqual((g["spots_ok"], g["gate_runs"], g["spots"]["1"]["sides"]), (True, 3, None))
        # spot 5 wins 4 of its last 6, every win from the killer's side: memory, not both angles
        five = [rep(5, **{"from": "killer"})] * 4 + [rep(5, won=False, **{"from": "decoy"})] * 2
        g = xs.score(base + five)
        self.assertEqual((g["spots"]["5"]["last_pct"], g["spots"]["5"]["sides"]["ok"]), (66.7, False))
        self.assertEqual((g["spots_ok"], g["gate_runs"]), (False, 0))
        five[-1] = rep(5, **{"from": "decoy"})  # the decoy at 1 of 2: both at 50 % or better
        g = xs.score(base + five)
        self.assertEqual((g["spots_ok"], g["gate_runs"]), (True, 3))


if __name__ == "__main__":
    unittest.main()
