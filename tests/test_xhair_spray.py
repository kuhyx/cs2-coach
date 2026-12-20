"""A spray kill is no win (idea 1797519772-4): the score, the spots' recent lists, the e2e check."""
from __future__ import annotations

import unittest

from coach import xhairreplay as xr
from coach import xhairscore as xs
from tests.test_xhairscore import rep

CHECK = "shots and first hit logged; a kill is won only in 3 shots or fewer, the first hit on his head, or one sniper shot"


def sprayed(spot: int = 1, **kw: object) -> dict:
    return rep(spot, won=False, result="won_spray", shots=17, hits=3, head_hits=1, first_head=False) | kw


class SprayTest(unittest.TestCase):
    def test_won_needs_few_shots_and_the_head_first(self) -> None:
        self.assertTrue(xs.won(rep(1, shots=3, first_head=True)))
        self.assertTrue(xs.won(rep(1)))  # an older row: no shots logged, its one hit on the head
        self.assertTrue(xs.won(rep(1, hits=0, head_hits=0)))  # a kill with no hurt event logged
        for r in (sprayed(), sprayed(won=True), rep(1, shots=4, first_head=True), rep(1, shots=2, first_head=False),
                  rep(1, shots=16, first_head=None), rep(1, hits=2, head_hits=0), rep(1, won=False)):
            self.assertFalse(xs.won(r), r)
        self.assertFalse(xs.spray(rep(1, won=False)))
        self.assertTrue(xs.spray(rep(1, shots=5)))

    def test_score_and_spots_count_it_lost(self) -> None:
        g = xs.score([rep(1, shots=1, first_head=True), sprayed(), rep(2, shots=17, first_head=True)])
        self.assertEqual((g["won"], g["won_pct"], g["fails"]), (1, 33.3, {"won_spray": 1}))
        self.assertEqual((g["spots"]["1"]["won"], g["spots"]["1"]["last_pct"], g["spots"]["2"]["won"]), (1, 50.0, 0))
        self.assertFalse(xs.clean(rep(1, shots=17)))

    def test_weigh_counts_it_a_loss(self) -> None:
        ss = [{"label": "s1", "match_deg": 10.0}]
        rows = [rep(1, match_deg=10.0, _date="2026-12-17", shots=s) for s in (17, 5, 16, 1, 2)]
        out = xr.weigh(ss, rows, "2026-12-17")
        self.assertEqual((out[0]["recent"], out[0]["retired"]), ([False, False, False, True, True], False))

    def test_e2e_check(self) -> None:
        lost = rep(1, won=False, result="lost", shots=4, hits=0, head_hits=0, first_head=None)
        ok = [rep(1, shots=2, first_head=True), sprayed(), lost, {"event": "complete"}]
        self.assertTrue(dict(xr.test_checks(ok))[CHECK])
        self.assertTrue(dict(xr.test_checks([lost, lost | {"hits": 1, "first_head": False}]))[CHECK])  # no kill
        for bad in ([], [{"event": "complete"}], [rep(1, shots=2)], [rep(1, first_head=True)], [lost | {"first_head": True}],
                    [lost | {"hits": 1}], [lost | {"won": True}], [rep(1, shots=5, first_head=True)],
                    [rep(1, shots=1, first_head=False)], [sprayed(won=True)], [sprayed(shots=2, first_head=True)]):
            self.assertFalse(dict(xr.test_checks(bad))[CHECK], bad)

if __name__ == "__main__":
    unittest.main()
