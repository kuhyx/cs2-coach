"""coach.dmbursts: his mouse1 presses, bursts, long bursts, bullets and GSI ammo, each its own
count (review 1797522606)."""
from __future__ import annotations

import random
import unittest
from pathlib import Path
from unittest import mock

from coach import dmbursts as B
from coach import dmdrill as dm
from coach import session_math as SM


def s(t: float, gun: str | None = "weapon_ak47", ammo: int | None = None, me: bool = True) -> dict:
    return {"t": t, "gun": gun, "me": me} | ({} if ammo is None else {"ammo": ammo})


class CountTest(unittest.TestCase):
    def test_bursts_count_long_holds_of_guns_that_fire_while_held(self) -> None:
        clicks = [(1.0, "b+", "1"), (1.2, "b-", "1"),            # AK, a tap: 3 bullets
                  (2.0, "b+", "1"), (2.6, "b-", "1"),            # AK, a spray: 7
                  (3.0, "b+", "2"), (3.1, "b-", "2"),            # right click: not a burst
                  (3.5, "b-", "1"),                              # release with no press seen
                  (5.0, "b+", "1"), (6.0, "b-", "1"),            # deagle held: one shot
                  (7.0, "b+", "1"), (7.9, "b-", "1"),            # knife swing: no burst, no bullet
                  (9.0, "b+", "1"), (9.4, "b-", "1")]            # the CZ fires while held: 5
        ss = [s(0.5), s(4.0, None), s(4.5, "weapon_deagle"), s(6.5, "weapon_knife_karambit"), s(8.5, "weapon_cz75a")]
        c = B.count(clicks, ss, [])
        self.assertEqual(c, {"presses": 5, "dead_presses": 0, "bursts": 3, "long_bursts": 1, "bullets": 16,
                             "holds_ms": [200, 600, 400], "gsi_ammo": None, "board_clicks": 0})
        self.assertEqual(B.count([(0.1, "b+", "1"), (0.9, "b-", "1")], ss, [])["long_bursts"], 1)  # before any post: a rifle
        self.assertEqual(B.check(c), {"n": 1, "of": 3})

    def test_clicks_while_dead_are_no_bursts(self) -> None:
        """Review 1798639088: 454 clicks while dead watered the burst share down."""
        clicks = [(1.0, "b+", "1"), (1.6, "b-", "1")]  # one 600 ms spray
        for i in range(10):                            # 10 clicks on the death screen
            clicks += [(3.0 + i / 4, "b+", "1"), (3.1 + i / 4, "b-", "1")]
        c = B.count(clicks, [s(0.5)], [(0, 10)], [(3.0, 6.0)])
        self.assertEqual((c["presses"], c["dead_presses"], c["bursts"], c["long_bursts"], c["bullets"], c["holds_ms"]),
                         (11, 10, 1, 1, 7, [600]))
        self.assertEqual(B.check(c), {"n": 1, "of": 1})
        self.assertEqual(B.line(c), "; mouse1 11 presses (10 while dead, in no burst), 1 bursts, about 7 bullets")

    def test_a_press_alive_stays_and_one_at_the_respawn_counts(self) -> None:
        clicks = [(1.0, "b+", "1"), (2.5, "b-", "1"),  # pressed alive, held past death: a burst
                  (3.0, "b+", "1"), (4.5, "b-", "1"),  # pressed dead, released alive: none
                  (4.0, "b+", "2"), (6.0, "b+", "1"), (6.1, "b-", "1")]  # the respawn post: alive
        c = B.count(clicks, [s(0.5)], [(0, 10)], [(2.0, 4.0), (5.0, 6.0)])
        self.assertEqual((c["presses"], c["dead_presses"], c["holds_ms"]), (3, 1, [1500, 100]))

    def test_bullets_from_hold_and_fire_rate(self) -> None:
        self.assertEqual([B.bullets("weapon_ak47", h) for h in (0, 99, 100, 499, 500)], [1, 1, 2, 5, 6])
        self.assertEqual(B.bullets("weapon_m4a1_silencer", 5000), 20)  # a magazine at most
        self.assertEqual((B.bullets("weapon_usp_silencer", 2000), B.bullets(None, 250)), (1, 3))
        self.assertTrue(B.fires_held(None) and B.fires_held("weapon_ak47") and B.fires_held("weapon_mystery_rifle"))
        self.assertFalse(B.fires_held("weapon_glock") or B.fires_held("weapon_hegrenade") or B.fires_held("weapon_bayonet"))

    def test_bullets_never_fewer_than_bursts(self) -> None:
        """The self-test the review asked for: bullets >= bursts >= long bursts, presses >= bursts."""
        rng = random.Random(7)
        guns = [None, "weapon_ak47", "weapon_m4a1_silencer", "weapon_usp_silencer", "weapon_knife", "weapon_p90"]
        for _ in range(50):
            ss = [s(t, rng.choice(guns)) for t in range(0, 100, 5)]
            clicks, t = [], 0.0
            for _ in range(rng.randint(0, 60)):
                t += rng.uniform(0.05, 2.0)
                clicks.append((t, "b+", "1"))
                t += rng.uniform(0.0, 1.5)
                clicks.append((t, "b-", "1"))
            c = B.count(clicks, ss, [(0, 100)])
            self.assertGreaterEqual(c["bullets"], c["bursts"])
            self.assertGreaterEqual(c["bursts"], c["long_bursts"])
            self.assertGreaterEqual(c["presses"], c["bursts"])
            self.assertEqual(len(c["holds_ms"]), c["bursts"])

    def test_gsi_ammo_drops_of_one_gun_on_the_map(self) -> None:
        ss = [s(0, ammo=30), s(1, ammo=27), s(2, ammo=20),      # 10 fired
              s(3, ammo=30),                                    # reloaded: nothing
              s(4, "weapon_usp_silencer", 12), s(5, ammo=28),   # switches: nothing
              s(6, ammo=25, me=False), s(7, ammo=22),           # watching another: not his
              s(8, ammo=None), s(9, ammo=15),                   # no ammo in a post
              s(20, ammo=10)]                                   # off the map
        self.assertEqual(B.gsi_ammo(ss, [(0, 10)]), 10)
        self.assertIsNone(B.gsi_ammo([s(0), s(1)], [(0, 10)]))  # posts before "ammo"
        self.assertIsNone(B.gsi_ammo(ss, [(30, 40)]))

    def test_the_gsi_sample_carries_the_magazine(self) -> None:
        ws = {"weapon_0": {"name": "weapon_knife", "state": "holstered"},
              "weapon_1": {"name": "weapon_ak47", "state": "active", "ammo_clip": 17, "ammo_clip_max": 30}}
        self.assertEqual({k: SM.gsi_sample({"player": {"weapons": ws}})[k] for k in ("gun", "ammo")}, {"gun": "weapon_ak47", "ammo": 17})
        self.assertIsNone(SM.gsi_sample({})["ammo"])


class ReportTest(unittest.TestCase):
    def test_judge_leaves_dead_clicks_out_of_the_session_and_its_maps(self) -> None:
        def post(t: float, hp: int, deaths: int) -> dict:
            return {"t": t, "gun": "weapon_ak47", "me": True, "hp": hp, "deaths": deaths, "map": "de_dust2", "phase": "live", "mode": "deathmatch"}
        clicks = [(1.0, "b+", "1"), (1.6, "b-", "1")]
        for i in range(10):
            clicks += [(3.0 + i / 4, "b+", "1"), (3.1 + i / 4, "b-", "1")]
        with mock.patch.object(dm.dmshots, "first", return_value={}), \
                mock.patch.object(dm, "load", return_value={"guns": ["weapon_ak47"], "rule": "tap"}):
            r = dm.judge({"mode": "deathmatch"}, [post(0, 100, 0), post(2.0, 0, 1), post(6.0, 100, 1)],
                         [Path("x")], clicks, [(0, 10)], 600.0)["rules"]
        self.assertEqual((r["presses"], r["dead_presses"], r["bursts"], r["long_bursts"]), (11, 10, 1, 1))
        self.assertIn({"n": 1, "of": 1}, [{k: c[k] for k in ("n", "of")} for c in r["checks"] if "of" in c])  # not 1 of 11
        self.assertIn("(1 of 1 bursts; BROKE, <= 10.0)", dm.report(r))
        with mock.patch.object(dm.dmmaps.dmbursts, "count", wraps=B.count) as counted, \
                mock.patch.object(dm.dmshots, "first", return_value={}):
            dm.judge({"mode": "deathmatch"}, [post(0, 100, 0), post(2.0, 0, 1), post(6.0, 100, 1)], [Path("x")], clicks, [(0, 10)], 600.0)
        self.assertEqual([c.args[3] for c in counted.call_args_list], [[(2.0, 6.0)]] * 2)  # the session and its map

    def test_judge_keeps_the_counts_and_the_line_shows_them(self) -> None:
        clicks = [(1.0, "b+", "1"), (1.2, "b-", "1"), (2.0, "b+", "1"), (2.6, "b-", "1")]
        ss = [s(0, ammo=30), s(1.5, ammo=27), s(3.0, ammo=20)]
        with mock.patch.object(dm.dmshots, "first", return_value={}), \
                mock.patch.object(dm, "load", return_value={"guns": ["weapon_ak47"], "rule": "tap"}):
            r = dm.judge({"mode": "deathmatch"}, ss, [Path("x")], clicks, [(0, 10)], 600.0)["rules"]
        self.assertEqual({k: r[k] for k in ("presses", "bursts", "long_bursts", "bullets", "holds_ms", "gsi_ammo")},
                         {"presses": 2, "bursts": 2, "long_bursts": 1, "bullets": 10, "holds_ms": [200, 600], "gsi_ammo": 10})
        line = dm.report(r)
        self.assertIn("bursts past 5 bullets (%) 50.0 (1 of 2 bursts; BROKE, <= 10.0)", line)
        self.assertIn("BROKE, <= 10.0); offline games (bots, not Valve's DM) 0 (kept, <= 0); mouse1 2 presses, 2 bursts, about 10 bullets (GSI ammo 10)", line)
        self.assertEqual(B.line(r | {"gsi_ammo": None}), "; mouse1 2 presses, 2 bursts, about 10 bullets")
        self.assertEqual(B.line({"bursts": 142}), "")  # sessions before the counts
