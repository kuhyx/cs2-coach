"""The xhair drill's head-height line (idea 1797519772-7): coach.xhairhint."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import xhairhint as xh
from coach import xhairreplay as xr

HINT_CHECK = xh.checks([])[0][0]  # by name, not last: other checks may come after it


def rep(spot: int, won: bool, test: int | None = None, hint: bool = False) -> dict:
    r = {"spot": spot, "result": "won" if won else "lost", "won": won, "shots": 1, "hits": 1 if won else 0,
         "head_hits": 1 if won else 0, "first_head": True if won else None, "hint": hint}
    return r | ({"test": test} if test else {})


class RuleTest(unittest.TestCase):
    def test_weak_and_fixed(self) -> None:
        self.assertTrue(xh.weak([False] * 6))
        self.assertTrue(xh.weak([True] * 4 + [True] + [False] * 5))  # 1 of the last 6: 17 %
        self.assertFalse(xh.weak([True, True] + [False] * 4))       # 2 of 6: 33 %
        self.assertFalse(xh.weak([False] * 5))                      # fewer than 6 reps
        self.assertTrue(xh.fixed([False, True, True]))
        self.assertFalse(xh.fixed([True, False, False, True]))

    def test_replay(self) -> None:
        L, W = False, True
        # a weak spot: 3 hinted reps, a test rep in between not hinted and using none up
        reps = [rep(1, L), rep(1, L, test=1), rep(1, L), rep(1, L), rep(1, L)]
        self.assertEqual(xh.replay(reps, {1: [L] * 6}), [True, False, True, True, True])  # still weak after 3: 3 more
        # 2 of the last 3 won: off at once
        self.assertEqual(xh.replay([rep(1, W), rep(1, W), rep(1, L)], {1: [L] * 6}), [True, True, False])
        # a spot turns weak during the session; another spot is untouched
        reps = [rep(2, L) for _ in range(6)] + [rep(3, L), rep(2, W), rep(2, L)]
        self.assertEqual(xh.replay(reps, {}), [False] * 7 + [True, True])

    def test_stage_rows(self) -> None:
        self.assertEqual(xh.stage_rows(None), [])
        rows = xh.stage_rows({"label": "a (turned)", "match_deg": 4.0})
        self.assertEqual(rows, [{"label": "a (turned)", "match_deg": 4.0, "result": "lost"}] * 6)
        out = xr.weigh([{"label": "a (turned)", "match_deg": 4.0}, {"label": "a", "match_deg": 4.0}], rows, "d")
        self.assertEqual([s["recent"] for s in out], [[False] * 6, []])

    def test_checks(self) -> None:
        ok = [rep(1, False, hint=True), rep(2, True, test=1), {"event": "complete"}]
        self.assertTrue(dict(xr.test_checks(ok))[HINT_CHECK])
        for bad in ([], [rep(1, False)],                                          # none hinted
                    [rep(1, False, hint=True), rep(1, False, test=1, hint=True)],  # hinted in a test lap
                    [rep(1, False, hint=True), {k: v for k, v in rep(2, True).items() if k != "hint"}]):
            self.assertFalse(xh.hint_ok(bad), bad)

    def test_stage_makes_the_first_spot_weak(self) -> None:
        s = {"label": "x", "match_deg": 3.0, "me": {"weapon": "weapon_ak47", "pos": [0, 0, 0], "ang": [0, 0]},
             "killer": {"pos": [300, 0, 0]}, "me_frames": [[0, 0, 0, 0, 0, 0]]}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(xr, "test_spots", return_value=[s]):
            opts = xr.test_stage(Path(tmp), 1)
            self.assertEqual(len(opts["rows"]), 6 + 5)  # the hint's and the placement rep's (xhairplace)
            body = xr.session(xr.TEST_MAP, **opts)
            self.assertEqual(body["spots"][0]["recent"], [False] * 10)
            self.assertTrue(body["spots"][0]["place"]["on"])
            staged = json.loads(xr.spot_file(xr.TEST_MAP, opts["folder"]).read_text())
            self.assertEqual(staged[0]["label"], "x (turned)")

    def test_constants_match_the_plugin(self) -> None:
        src = (xr.ROOT / "plugins" / "XhairReplay" / "Hint.cs").read_text()
        self.assertIn(f"public const int Last = {xh.HINT_LAST}, Reps = {xh.HINT_REPS}, OffLast = {xh.OFF_LAST}, "
                      f"OffWins = {xh.OFF_WINS};", src)
        self.assertIn(f"public const float Below = {xh.HINT_PCT / 100:g}f;", src)


if __name__ == "__main__":
    unittest.main()
