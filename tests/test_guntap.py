"""The damage table against the game's own numbers (strafedrill/results.jsonl, helmeted bot)."""
from __future__ import annotations

import unittest

from coach import guntap as gt


class GunTapTest(unittest.TestCase):
    def test_head_damage_matches_the_game(self) -> None:
        for weapon, dist, seen in (("weapon_ak47", 743, (107, 108)), ("weapon_ak47", 1184, (106, 106)),
                                   ("weapon_famas", 421, (81, 81)), ("weapon_cz75a", 200, (80, 83)),
                                   ("weapon_p250", 0, (96, 98)), ("weapon_usp_silencer", 0, (69, 71))):
            hurt, left = gt.hit_damage(weapon, dist, gt.HEAD)
            self.assertTrue(seen[0] <= hurt <= seen[1], (weapon, dist, hurt))
            self.assertLess(left, gt.ARMOR)

    def test_hits_to_kill(self) -> None:
        self.assertEqual(gt.head_hits("weapon_ak47", 743), 1)
        self.assertEqual(gt.head_hits("ak47", 3500), 2)  # the range takes it under 100
        self.assertEqual([gt.head_hits(w, 300) for w in ("weapon_p250", "weapon_usp_silencer", "weapon_mp5sd",
                                                         "weapon_famas", "weapon_m4a1_silencer", "weapon_awp")],
                         [2, 2, 2, 2, 2, 1])
        self.assertEqual(gt.body_hits("weapon_ak47", 0), 4)
        self.assertEqual(gt.body_hits("weapon_awp", 0), 1)
        self.assertEqual(gt.head_hits("weapon_awp", -5), gt.head_hits("weapon_awp", 0))  # no negative range

    def test_armor_runs_out(self) -> None:
        # the glock's chest hits (30 x 0.5 = 15 each, armor 7.5 lost) never strip 100 armor before the kill
        self.assertEqual(gt.body_hits("weapon_glock", 0), 7)
        # a weak armor-piercing gun on a long fight: armor gone, the rest of the hit goes to health
        hurt, left = gt.hit_damage("weapon_p250", 0, gt.HEAD, armor=10)
        self.assertEqual((hurt, left), (int(152 - 20), 0))
        self.assertGreater(gt.hits("weapon_p250", 0, gt.HEAD), 0)

    def test_allowance_and_doable(self) -> None:
        self.assertEqual(gt.shots_allowed("weapon_ak47", 700), 3)
        self.assertEqual(gt.shots_allowed("weapon_usp_silencer", 300), 4)
        self.assertTrue(gt.doable("weapon_usp_silencer", 300))
        self.assertFalse(gt.doable("weapon_usp_silencer", 6000))  # the falloff: 4+ head hits

    def test_unknown_weapon(self) -> None:
        with self.assertRaises(ValueError):
            gt.head_hits("weapon_knife", 100)
        with self.assertRaises(ValueError):
            gt.body_hits("weapon_nova", 100)
