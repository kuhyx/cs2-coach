"""coach.peekslow: no shot on an AWP or Scout spot ends the rep (Slow.cs)."""
from __future__ import annotations

import unittest
from pathlib import Path

from coach import peekslow
from coach.peekslow import LOGGED, RULE, SLOW_EXTRA_S, STAGED, TEST_SLOW_S, TIMEOUT_SLOW

AWP = {"killer_weapon": "weapon_awp", "slow_s": 6.0}
RIFLE = {"killer_weapon": "weapon_ak47", "slow_s": None}
SLOW = {"result": TIMEOUT_SLOW, "killer_weapon": "weapon_ak47", "slow_s": TEST_SLOW_S, "shots": 0, "counted": False}


def ok(reps: list[dict]) -> dict:
    return dict(peekslow.checks(reps))


class PluginTest(unittest.TestCase):
    def test_the_plugin_has_the_same_numbers(self) -> None:
        src = (Path(__file__).parents[1] / "plugins/PeekReplay/PeekReplay.Slow.cs").read_text()
        for name, v in (("SlowExtraS", SLOW_EXTRA_S), ("TestSlowS", TEST_SLOW_S)):
            self.assertIn(f"const float {name} = {v:g}f;", src)
        self.assertIn(f'TimeoutSlow = "{TIMEOUT_SLOW}"', src)


class ChecksTest(unittest.TestCase):
    def test_a_staged_slow_rep_and_logged_rows_pass(self) -> None:
        self.assertEqual(ok([AWP, RIFLE, SLOW]), {LOGGED: True, RULE: True, STAGED: True})

    def test_a_row_without_slow_s_fails(self) -> None:
        self.assertFalse(ok([{"killer_weapon": "weapon_awp", "slow_s": None}, SLOW])[LOGGED])
        self.assertFalse(ok([{"killer_weapon": "weapon_ak47"}, SLOW])[LOGGED])  # an old plugin
        self.assertFalse(ok([{**RIFLE, "slow_s": 6.0}, SLOW])[LOGGED])
        self.assertFalse(ok([])[LOGGED])

    def test_a_slow_rep_with_a_shot_or_counted_fails(self) -> None:
        self.assertFalse(ok([SLOW, {**SLOW, "shots": 1}])[RULE])
        self.assertFalse(ok([{**SLOW, "counted": True}])[RULE])
        self.assertFalse(ok([{**SLOW, "slow_s": None}])[RULE])
        self.assertFalse(ok([])[RULE])

    def test_no_staged_slow_rep_fails(self) -> None:
        self.assertFalse(ok([AWP, RIFLE])[STAGED])
        self.assertFalse(ok([{**SLOW, **AWP}])[STAGED])  # a real AWP spot's is no staged one


if __name__ == "__main__":
    unittest.main()
