"""The gate counts test laps, not the weighted drill's runs (idea 1797519772-5): the score, the
session's fields, the e2e check."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from coach import xhairreplay as xr
from coach import xhairscore as xs
from tests.test_drill_selftests import MATCHES
from tests.test_xhairscore import rep

CHECK = "a test lap: different spots drawn evenly, numbered, played whole (at most 3)"


def lap(n: int, spots: list[int], session: str = "a", **kw: object) -> list[dict]:
    return [rep(s, test=n, test_rep=i + 1, test_len=len(spots), session=session) | kw for i, s in enumerate(spots)]


class TestLapsTest(unittest.TestCase):
    def test_only_whole_clean_laps_count(self) -> None:
        train = [rep(1 + i % 5) for i in range(25)]
        laps = lap(1, [1, 2, 3, 4, 5]) + lap(2, [5, 4, 3, 2, 1]) + lap(3, [2, 3, 1, 5, 4])[:4]
        g = xs.score(train + laps)
        self.assertEqual((g["test_laps"], g["clean_laps"], g["gate_runs"]), (3, 2, 2))
        spoiled = lap(1, [1, 2, 3, 4, 5])
        spoiled[2] = spoiled[2] | {"head_hits": 0}
        self.assertEqual(xs.score(train + spoiled)["clean_laps"], 0)
        # lap 1 of a resumed session is a lap of its own
        g = xs.score(train + lap(1, [1, 2, 3, 4, 5]) + lap(1, [1, 2, 3, 4, 5], session="b"))
        self.assertEqual((g["test_laps"], g["gate_runs"]), (2, 2))
        self.assertEqual(xs.score(train)["gate_runs"], 0)  # no test lap: the gate has no run

    def test_session_fields(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            xr.write(MATCHES, Path(tmp))
            s = xr.session("de_dust2", Path(tmp), run_len=5, rows=[])
            self.assertEqual((s["test_after_s"], s["test_laps"]), (660, 3))
            self.assertEqual(xr.session("de_dust2", Path(tmp), run_len=5, rows=[], test_after_s=0)["test_after_s"], 0)

    def test_e2e_check(self) -> None:
        self.assertTrue(dict(xr.test_checks([rep(1)] + lap(1, [3, 1, 2]) + [{"event": "complete"}]))[CHECK])
        for bad in ([rep(1)], lap(1, [1, 1, 2]), lap(1, [1, 2, 3])[:2], lap(4, [1, 2]),
                    [r | {"test_rep": 1} for r in lap(1, [1, 2])]):
            self.assertFalse(dict(xr.test_checks(bad))[CHECK], bad)


if __name__ == "__main__":
    unittest.main()
