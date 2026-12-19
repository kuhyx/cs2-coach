"""coach.strafedrill: counter-strafe spots from lost duels, the session part, and the plugin's rows scored."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import strafeburst as sb, strafedrill as sd, strafekinds as sk
from tests.test_xhairreplay import duel

W = sk.checks([])[0][0]  # the W rep's check: tests/test_strafekinds.py
OWN = {W, *(n for n, _ in sb.checks([]))}  # ...and the burst's: tests/test_strafeburst.py


class LimitTest(unittest.TestCase):
    def test_limit_matches_analyze(self) -> None:
        self.assertEqual(sd.limit("weapon_ak47"), 73.1)       # 215 * 0.34
        self.assertEqual(sd.limit("weapon_unknown"), 78.2)    # 230 default


class SpotTest(unittest.TestCase):
    def test_spot_at_contact_facing_him(self) -> None:
        s = sd.spot(duel(), "de_dust2")
        assert s is not None
        self.assertEqual(s["me"]["pos"], [30.0, 0.0, 0.0])   # contact -1.0 s = frame 30
        self.assertEqual(s["killer"]["pos"], [0.0, 1000.0, 0.0])
        self.assertAlmostEqual(s["me"]["ang"][1], 91.7, places=1)  # yaw toward him
        self.assertEqual(s["dist"], 1000)
        self.assertEqual(s["limit"], sd.limit("weapon_m4a1_silencer"))
        self.assertEqual(s["label"], "Long A vs Long Doors")
        walk = s["killer_frames"]  # the killer's path in: -4.0 .. -1.0 s, times from its start
        self.assertEqual((len(walk), walk[0][0], walk[-1][0]), (31, 0.0, 3.0))
        self.assertEqual(walk[-1][1:4], s["killer"]["pos"])  # it ends where he stood at contact

    def test_contact_at_the_trace_start_has_no_walk(self) -> None:
        s = sd.spot(duel(shots=[-4.0]), "de_dust2")
        assert s is not None
        self.assertEqual(s["killer_frames"], [])

    def test_no_shots_contact_is_death(self) -> None:
        s = sd.spot(duel(shots=[]), "de_dust2")
        assert s is not None
        self.assertEqual(s["me"]["pos"], [40.0, 0.0, 0.0])

    def test_untraced_is_none(self) -> None:
        self.assertIsNone(sd.spot(duel(traced=False), "de_dust2"))

    def test_spots_nearest_first(self) -> None:
        far = duel("Mid")
        for f in far["trace"]["frames"]:
            f["killer"][1] = 3000.0
        out = sd.spots([{"map": "de_dust2", "lost_duels": [far, duel(), duel(traced=False)]},
                        {"lost_duels": [duel()]}, {"map": "de_nuke", "lost_duels": None}])
        self.assertEqual([s["dist"] for s in out["de_dust2"]], [1000, 3000])
        self.assertEqual(list(out), ["de_dust2"])


class FileTest(unittest.TestCase):
    def test_write_maps_session(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "strafe"
            self.assertEqual(sd.write([{"map": "de_dust2", "lost_duels": [duel()]}], out), [out / "strafe_de_dust2.json"])
            self.assertEqual(sd.maps(["de_mirage", "de_dust2"], out), ["de_dust2"])
            s = sd.session("de_dust2", out, laps=2)
            self.assertEqual((s["laps"], len(s["spots"])), (2, 1))

    def test_write_loads_matches_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(sd.setups, "load_matches", return_value=[]) as load:
            self.assertEqual(sd.write(None, Path(tmp)), [])
            load.assert_called_once()

    def test_main_prints_files(self) -> None:
        with mock.patch.object(sd, "write", return_value=[Path("/x/a.json")]), mock.patch("builtins.print") as pr:
            sd.main()
        pr.assert_called_once_with(Path("/x/a.json"))


def rep(moving: bool | None = False, won: bool = True, speed: float | None = 20.0,
        react: float | None = 0.4, t: float = 100.0) -> dict:
    return {"t": t, "result": "won" if won else "lost", "won": won, "moving": moving, "speed": speed, "react_s": react}


class ScoreTest(unittest.TestCase):
    def test_moving_pct(self) -> None:
        rs = [rep() for _ in range(8)] + [rep(moving=True, speed=150.0, won=False), rep(moving=True, speed=120.0)]
        g = sd.score(rs)
        self.assertEqual((g["reps"], g["shots"], g["moving"]), (10, 10, 2))
        self.assertEqual(g["moving_pct"], 20.0)
        self.assertEqual(g["won_pct"], 90.0)
        self.assertEqual(g["speed"], 20.0)
        self.assertEqual(g["react_s"], 0.4)

    def test_few_shots_until_the_end(self) -> None:
        rs = [rep(), rep(moving=None, speed=None, react=None, won=False)]
        self.assertIsNone(sd.score(rs)["moving_pct"])
        g = sd.score(rs + [{"t": 300.0, "event": "timeup"}])
        self.assertEqual(g["moving_pct"], 0.0)
        self.assertEqual(g["ended"], "timeup")
        self.assertFalse(g["complete"])

    def test_nothing_and_windows(self) -> None:
        g = sd.score([])
        self.assertIsNone(g["moving_pct"])
        self.assertIsNone(g["won_pct"])
        self.assertEqual(sd.score([rep(t=100.0), rep(t=900.0)], wins=[(90.0, 110.0)])["reps"], 1)


    def test_counter_pct_counts_parked_and_caps_while_moving(self) -> None:
        c = {"stop": "counter"}
        rs = [rep() | c for _ in range(8)] + [rep() | {"stop": "still"}, rep() | {"stop": "release"},
                                              {"t": 100.0, "result": "parked", "moving": None, "stop": None}]
        g = sd.score(rs)
        self.assertEqual((g["counter"], g["counter_pct"], g["parked"]), (8, 72.7, 1))
        self.assertEqual(g["stops"], {"counter": 8, "still": 1, "release": 1})
        self.assertEqual(g["speed_stops"], {})  # rows from before the keys were read
        moved = [rep() | c for _ in range(8)] + [rep(moving=True) | {"stop": "moving", "prefire": True}] * 2
        g = sd.score(moved)
        self.assertEqual((g["moving_pct"], g["counter_pct"], g["prefires"]), (20.0, sd.COUNTER_CAP, 2))
        self.assertIsNone(sd.score([rep()] * 10)["counter_pct"])  # rows from before the stop was named

    def test_counter_is_told_by_keys_and_the_speed_rule_kept_beside(self) -> None:
        keyed = [rep() | {"stop": "counter", "speed_stop": "counter"}] * 4 + [rep() | {"stop": "release", "speed_stop": "counter"}] * 6
        g = sd.score(keyed)  # a release that slowed fast: counter by speed, release by keys
        self.assertEqual((g["counter_pct"], g["release_pct"]), (40.0, 60.0))
        self.assertEqual(g["speed_stops"], {"counter": 10})

    def test_releases_over_a_fifth_hold_counter_pct_under_the_gate(self) -> None:
        c, rel = {"stop": "counter"}, {"stop": "release"}
        rs = [rep() | c for _ in range(7)] + [rep() | rel] * 2 + [rep(moving=True) | rel]
        g = sd.score(rs)  # the moving release (a later shot moved) is a moving shot, not a release
        self.assertEqual((g["release"], g["release_pct"], g["counter_pct"]), (2, 20.0, 70.0))
        g = sd.score(rs + [rep() | rel])
        self.assertEqual((g["release_pct"], g["counter_pct"], sd.RELEASE_MAX), (27.3, sd.COUNTER_CAP, 20.0))

    def test_selftest_fails_a_bot_shown_to_a_still_player_or_a_still_clean_win(self) -> None:
        ok = {"result": "won", "speed": 0, "moving": False, "stop": "release", "taps": 2, "dmg_dealt": 100, "bot_hp_end": 0,
              "clean": False, "shown_fast_ms": 300, "over": None, "up_ms": 180, "away": ["idle", "scoreboard"], "away_s": 4.6,
              "long": True, "first_hit": "chest", "streak": 2, "held_s": 1.0}
        names = lambda rs: [n for n, good in sd.test_checks(rs) if not good and n not in OWN]
        self.assertEqual(names([ok]), [])
        self.assertEqual(names([ok | {"shown_fast_ms": 900}]), ["the bot came only while he strafed (above the limit in the last 0.3 s)"])
        for stood in ({"stop": "still", "speed": 40.0}, {}):  # a still win, a release at 0 u/s
            self.assertEqual(names([ok | stood | {"clean": True, "first_hit": "head"}]), ["clean wins were told, never from standing still"])
        self.assertEqual(names([ok | {"speed": 20.0, "clean": True, "first_hit": "head"}]), [])

    def test_selftest_needs_a_long_first_bullet_and_clean_only_from_the_head(self) -> None:
        ok = {"result": "won", "speed": 20.0, "moving": False, "stop": "counter", "taps": 2, "dmg_dealt": 100, "bot_hp_end": 0,
              "clean": False, "shown_fast_ms": 30, "over": None, "up_ms": None, "away": ["idle", "scoreboard"], "away_s": 4.6,
              "long": True, "first_hit": "chest", "streak": 2, "held_s": 1.0}
        first = "the first bullet's place was logged at a long spot, and a clean win only with a head first hit"
        names = lambda rs: [n for n, good in sd.test_checks(rs) if not good and n not in OWN]
        self.assertEqual(names([ok, ok | {"long": False, "first_hit": "head", "clean": True}]), [])
        self.assertEqual(names([ok | {"long": False}]), [first])  # only mid range hits
        self.assertEqual(names([ok | {"first_hit": None}]), [first])  # no hit at the long spot
        self.assertEqual(names([ok | {"clean": True}]), [first])  # a body-first win made clean

    def test_stage_adds_the_nearest_long_spot(self) -> None:
        def at(dist: int, gun: str = "weapon_ak47") -> dict:
            return {"label": f"{dist}", "dist": dist, "me": {"weapon": gun}}
        every = [at(980), at(871, "weapon_p250"), at(264), at(161), at(916, "weapon_m4a1_silencer"), at(850)]
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(sd, "test_spots", return_value=every):
            opts = sd.test_stage(Path(tmp), 2)
            staged = json.loads(sd.spot_file(sd.TEST_MAP, opts["folder"]).read_text())
        self.assertEqual([s["dist"] for s in staged], [161, 264, 850])  # a rifle first, then the nearest

    def test_selftest_needs_both_pauses_on_a_played_rep(self) -> None:
        ok = {"result": "won", "speed": 0, "moving": False, "stop": "release", "taps": 2, "dmg_dealt": 100, "bot_hp_end": 0,
              "clean": False, "shown_fast_ms": 300, "over": None, "up_ms": 120, "long": True, "first_hit": "head",
              "streak": 2, "held_s": 1.0}
        away = "away paused the rep, not a row: no input for 3 s, then the scoreboard (the first rep's row tells both)"
        names = lambda rs: [n for n, good in sd.test_checks(rs) if not good and n not in OWN]
        both = ok | {"away": ["idle", "scoreboard"], "away_s": 5.0}
        self.assertEqual(names([both, ok | {"away": None, "away_s": None}]), [])
        self.assertEqual(names([both | {"result": "timeout_unseen"}]), [])  # the rep played after them may time out
        self.assertEqual(names([ok | {"result": "timeout_unseen", "away": None}, both]), [away])  # a row for the paused try
        self.assertEqual(names([ok | {"away": ["idle"], "away_s": 4.0}]), [away])  # no scoreboard pause
        self.assertEqual(names([both | {"away_s": None}]), [away])
        self.assertEqual(names([]), [n for n, _ in sd.test_checks([]) if n not in OWN])

    def test_selftest_fails_a_moving_shot_or_release_without_its_near_miss(self) -> None:
        ok = {"result": "won", "speed": 20.0, "moving": False, "stop": "release", "taps": 2, "dmg_dealt": 100,
              "bot_hp_end": 0, "clean": False, "shown_fast_ms": 30, "over": None, "early_ms": None, "up_ms": 180,
              "away": ["scoreboard", "idle"], "away_s": 3.1, "long": True, "first_hit": "stomach", "streak": 2, "held_s": 1.0}
        moved = ok | {"result": "moving", "won": False, "speed": 88.6, "limit": 73.1, "moving": True, "stop": "moving",
                      "over": 15.5, "early_ms": 15, "up_ms": None}
        soon = moved | {"speed": 60.0, "limit": 81.6, "over": None, "early_ms": 20}  # close pistol, under the limit
        names = lambda rs: [n for n, good in sd.test_checks(rs) if not good and n not in OWN]
        miss = "near misses were told: over by at a moving shot, the time from letting go at a release"
        self.assertEqual(names([ok, moved, soon]), [])
        self.assertEqual(names([ok, moved | {"over": None}]), [miss])
        self.assertEqual(names([ok | {"up_ms": None}]), [miss])
        self.assertEqual(names([{k: v for k, v in ok.items() if k != "over"}]), [miss])  # rows from before

    def test_selftest_needs_a_close_pistol_streak_broken(self) -> None:
        ok = {"result": "won", "speed": 20.0, "moving": False, "stop": "release", "taps": 2, "dmg_dealt": 100,
              "bot_hp_end": 0, "clean": False, "shown_fast_ms": 30, "over": None, "up_ms": 180,
              "away": ["idle", "scoreboard"], "away_s": 3.1, "long": True, "first_hit": "chest", "dist": 98, "weapon": "weapon_p250"}
        fail = ok | {"result": "moving", "won": False, "moving": True, "stop": "moving", "speed": 123.0, "limit": 81.6,
                     "over": 41.4, "up_ms": None, "trail": [212, 190, 160, 131, 123]}
        reps = [fail | {"streak": 0}, fail | {"streak": 1}, ok | {"streak": 2, "held_s": 1.0}]
        names = lambda rs: [n for n, good in sd.test_checks(rs) if not good and n not in OWN]
        broke = "a close pistol streak was broken: 2 moving fails in a row, then a rep held back, the trail logged"
        self.assertEqual(names(reps), [])
        self.assertEqual(names(reps[:2]), [broke])  # never held
        self.assertEqual(names(reps + [ok | {"streak": 1, "held_s": 1.0}]), [broke])  # held with no streak
        self.assertEqual(names(reps + [fail | {"streak": 2, "held_s": 1.0, "trail": None}]), [broke])  # no trail
        far = fail | {"dist": 420, "trail": None, "streak": 0}  # a moving fail elsewhere has no trail
        self.assertEqual(names(reps + [far, fail | {"weapon": "weapon_ak47", "trail": None, "streak": 0}]), [])

    def test_stage_adds_the_nearest_close_pistol_spot(self) -> None:
        def at(dist: int, gun: str = "weapon_ak47") -> dict:
            return {"label": f"{dist}", "dist": dist, "me": {"weapon": gun}}
        every = [at(871), at(265, "weapon_p250"), at(161), at(98, "weapon_p250"), at(264), at(331, "weapon_p250")]
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(sd, "test_spots", return_value=every):
            staged = lambda n: [s["dist"] for s in json.loads(sd.spot_file(sd.TEST_MAP, sd.test_stage(Path(tmp), n)["folder"]).read_text())]
            self.assertEqual(staged(2), [161, 264, 871, 98])  # rifles first, the long spot, the nearest close pistol
            self.assertEqual(staged(4), [161, 264, 871, 98])  # one already near: none added


if __name__ == "__main__":
    unittest.main()
