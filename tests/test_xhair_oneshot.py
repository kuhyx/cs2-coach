"""A one-shot AWP or Scout kill is a win (idea 1797771641-0): the score, the old rows, the e2e check, the plugin."""
from __future__ import annotations

import unittest
from pathlib import Path

from coach import xhairreplay as xr
from coach import xhairscore as xs
from tests.test_xhairscore import rep

MODEL = Path(__file__).resolve().parents[1] / "plugins/XhairReplay/Model.cs"


def body(weapon: str = "weapon_awp", shots: int = 1, **kw: object) -> dict:
    """A sniper kill on his body, as the plugin logs it now (won) or before (won_spray)."""
    return rep(5, weapon=weapon, shots=shots, hits=1, head_hits=0, first_head=False) | kw


def old(**kw: object) -> dict:
    return body(result="won_spray", won=False, **kw)


class OneShotTest(unittest.TestCase):
    def test_one_sniper_shot_is_won_and_clean(self) -> None:
        for w in ("weapon_awp", "weapon_ssg08"):
            self.assertTrue(xs.one_shot(body(w)))
            self.assertTrue(xs.won(body(w)) and xs.clean(body(w)) and not xs.spray(body(w)), w)
        self.assertFalse(xs.one_shot(body("weapon_ak47")))
        self.assertTrue(xs.spray(body("weapon_ak47")))  # a rifle's body hit first is still a spray
        self.assertFalse(xs.won(body("weapon_ak47")))

    def test_two_sniper_shots_stay_a_spray(self) -> None:
        self.assertTrue(xs.spray(body(shots=2)) and not xs.won(body(shots=2)))
        self.assertTrue(xs.spray(old(shots=2)) and not xs.won(old(shots=2)))
        self.assertFalse(xs.won(body(shots=None)))  # the 2026-12-15 rows: no shots logged, as before

    def test_old_rows_are_rescored(self) -> None:
        self.assertTrue(xs.won(old()) and xs.clean(old()))
        self.assertFalse(xs.won(old(weapon="weapon_ak47")))
        self.assertFalse(xs.won(body(result="noscope", won=False)))  # unscoped stays a loss
        g = xs.score([old(), old(), old(shots=2)])
        self.assertEqual((g["won"], g["fails"], g["spots"]["5"]["last_pct"]), (2, {"won_spray": 1}, 66.7))

    def test_weigh_counts_old_rows_won(self) -> None:
        ss = [{"label": "s5", "match_deg": 10.0}]
        rows = [old(match_deg=10.0, _date="2026-12-20", shots=s) for s in (1, 2, 1)]
        self.assertEqual(xr.weigh(ss, rows, "2026-12-21")[0]["recent"], [True, False, True])

    def test_kills_ok(self) -> None:
        self.assertTrue(xs.kills_ok([body(), body("weapon_ssg08"), old(shots=2)]))
        self.assertFalse(xs.kills_ok([old()]))  # the plugin must log it won now
        self.assertFalse(xs.kills_ok([body(shots=2)]))

    def test_plugin_judges_the_same(self) -> None:
        src = MODEL.read_text()
        for s in ("OneShot(weapon, shots)", '"weapon_awp" or "weapon_ssg08"', "AllHead("):
            self.assertIn(s, src)


if __name__ == "__main__":
    unittest.main()
