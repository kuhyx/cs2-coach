"""coach.strafeflowgap: the gap between letting go of the run key and the tap (review 1797611987)."""
from __future__ import annotations

import unittest

from coach import strafeflow as F
from coach import strafeflowgap as G
from coach import strafeflowlate
from tests.test_strafeflow import MISS, own, stop

LATE = strafeflowlate.test_checks([])[0][0]


def tap(gap: int | None, release: int | None = 60) -> dict:
    return {**stop("clean" if gap is not None else "let_go", 1), "pace": "self", "gap_ms": gap, "release_ms": release}


class StatsTest(unittest.TestCase):
    def test_the_median_gap_per_ten_stops_and_the_red_share(self) -> None:
        rs = [tap(40 + 10 * i) for i in range(10)] + [tap(140), tap(120), tap(None, 250), tap(-20)]
        s = G.stats(rs)
        self.assertEqual((s["gap_ms"], s["release_ms"], s["gap_trend_ms"]), (90, 60, [85, 120]))
        self.assertEqual(s["gap_red_pct"], round(100 * 7 / 13, 1))
        self.assertEqual(G.trend([tap(-5), tap(-2)]), [-3])  # the mean, toward zero as the plugin's integer division
        self.assertEqual(G.trend([tap(None, 250)]), [None])
        self.assertEqual(G.trend([]), [])

    def test_a_cue_row_s_gap_is_not_a_key_gap(self) -> None:
        cue = {**stop("clean", 1), "gap_ms": 716, "pace": "cue"}
        self.assertEqual(G.stats([cue]), {"gap_ms": None, "release_ms": None, "gap_trend_ms": [], "gap_red_pct": None,
                                         "late_under_ms": None, "late_tap_v": None, "under_by_gap": []} | strafeflowlate.under([]))

    def test_score_has_them(self) -> None:
        g = F.score([*own(), {"t": 200.0, "event": "complete", "stops": 6}])
        self.assertEqual((g["gap_ms"], g["release_ms"], g["gap_trend_ms"], g["gap_red_pct"]), (0, 16, [0], 0.0))


class ChecksTest(unittest.TestCase):
    def failed(self, rs: list[dict]) -> list[str]:
        return [name for name, ok in G.test_checks(rs) if not ok]

    def test_the_bot_lets_go_and_taps_in_one_tick(self) -> None:
        good = own()
        taps = "gap: a tap logs its gap to the run key's release, a let-go none and its release"
        self.assertEqual(self.failed(good), [])
        self.assertEqual(self.failed([{**r, "gap_ms": 100} if r["clean"] else r for r in good]), [taps])
        self.assertEqual(self.failed([{**r, "gap_ms": None} if r["clean"] else r for r in good]), [taps])
        self.assertEqual(self.failed([{**r, "gap_ms": 5} if r["result"] == "let_go" else r for r in good]), [taps])
        self.assertEqual(self.failed([{**r, "release_ms": None} if r["result"] == "let_go" else r for r in good]), [taps])
        self.assertEqual(self.failed([{**r, "gap_ms": 0} if r["result"] == "late_tap" else r for r in good]), [taps])
        self.assertEqual(self.failed([{**r, "gap_ms": None} if r["result"] == "late_tap" else r for r in good]), [taps, LATE])
        self.assertEqual(self.failed([MISS]), [taps, LATE])  # and no late tap timed (coach.strafeflowlate)


if __name__ == "__main__":
    unittest.main()
