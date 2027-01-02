"""coach.peektest's spray checks (split from tests/test_peektest.py for size)."""
from __future__ import annotations

import unittest
from pathlib import Path

from test_peektest import LAP1, LAP2, SPRAY, failed, rep

PLUGIN = Path(__file__).resolve().parents[1] / "plugins" / "PeekReplay"


class SprayTest(unittest.TestCase):
    def test_a_no_hit_spray_ends_the_rep_by_its_distance(self) -> None:
        name = "a no-hit spray ended its rep as spray_miss: 5 bullets past 900 u, 8 closer, not counted"
        far = SPRAY | {"shots": 5, "killer_bullets": 5, "dist": 1200.0}
        self.assertEqual(failed([*LAP1[:3], far, *LAP1[4:], *LAP2]), [])
        self.assertEqual(failed([*LAP1[:3], far | {"shots": 8, "killer_bullets": 8}, *LAP1[4:], *LAP2]), [name])  # past 900 u: 5
        self.assertEqual(failed([*LAP1[:3], SPRAY | {"shots": 5, "killer_bullets": 5}, *LAP1[4:], *LAP2]), [name])  # within: 8
        self.assertEqual(failed([*LAP1[:3], SPRAY | {"my_hits": 1}, *LAP1[4:], *LAP2]), [name])
        self.assertEqual(failed([*LAP1[:3], rep(2, "lost"), *LAP1[4:], *LAP2]), [name])  # none

    def test_only_the_bullets_at_the_killer_count(self) -> None:
        name = "a no-hit spray ended its rep as spray_miss: 5 bullets past 900 u, 8 closer, not counted"
        self.assertEqual(failed([*LAP1[:3], SPRAY | {"shots": 11}, *LAP1[4:], *LAP2]), [])  # 3 before he showed
        self.assertEqual(failed([*LAP1[:3], SPRAY | {"shots": 7}, *LAP1[4:], *LAP2]), [name])
        spray = (PLUGIN / "PeekReplay.Spray.cs").read_text()
        self.assertIn("if (_sightGt != null && !AtOtherMan) _killerBullets++;", spray)
        self.assertIn("_killerBullets < SprayBullets(d)", spray)
        self.assertIn("_killerBullets = 0;  // the bullets so far were at him", (PLUGIN / "PeekReplay.Other.cs").read_text())

    def test_every_rep_with_a_shot_logs_the_distance(self) -> None:
        self.assertEqual(failed([*LAP1[:5], LAP1[5] | {"dist": None}, *LAP2]),
                         ["every rep with a shot logged his distance to the bot at his last shot"])
