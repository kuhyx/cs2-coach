"""coach.spraydrill: spray spots at his duel distances with his guns, and the plugin's rows scored."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import spraydrill as sp
from tests.test_xhairreplay import duel


def gun(d: dict, name: str) -> dict:
    d["trace"]["me"]["weapon"] = name
    return d


class SpotTest(unittest.TestCase):
    def test_spray_guns(self) -> None:
        self.assertTrue(sp.sprays("weapon_ak47"))
        self.assertTrue(sp.sprays("mp9"))
        self.assertFalse(sp.sprays("weapon_awp"))
        self.assertFalse(sp.sprays("weapon_usp_silencer"))

    def test_pistol_duel_gets_his_main_spray_gun(self) -> None:
        out = sp.spots([{"map": "de_dust2", "lost_duels": [gun(duel(), "USP-S"), gun(duel(), "AK-47"),
                                                            gun(duel(), "AK-47"), gun(duel(), "MP9")]}])
        guns = [s["weapon"] for s in out["de_dust2"]]
        self.assertEqual(sorted(guns), ["weapon_ak47"] * 3 + ["weapon_mp9"])
        self.assertEqual(out["de_dust2"][0]["dist"], 1000)
        self.assertNotIn("limit", out["de_dust2"][0])

    def test_too_close_spots_are_left_out(self) -> None:
        def at(dist: float) -> dict:
            return {"map": "de_dust2", "round": 1, "label": "x", "me": {"weapon": "weapon_ak47"}, "killer": {}, "dist": dist}
        with mock.patch.object(sp.strafedrill, "spots", return_value={"de_dust2": [at(sp.MIN_DIST - 50), at(sp.MIN_DIST)]}):
            out = sp.spots([])  # up close the bot fills the screen: every bullet hits
        self.assertEqual([s["dist"] for s in out["de_dust2"]], [sp.MIN_DIST])

    def test_no_spray_gun_at_all_falls_back(self) -> None:
        out = sp.spots([{"map": "de_dust2", "lost_duels": [gun(duel(), "AWP")]}])
        self.assertEqual(out["de_dust2"][0]["weapon"], sp.FALLBACK)


class FileTest(unittest.TestCase):
    def test_write_maps_session(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "spray"
            self.assertEqual(sp.write([{"map": "de_dust2", "lost_duels": [duel()]}], out), [out / "spray_de_dust2.json"])
            self.assertEqual(sp.maps(["de_dust2", "de_nuke"], out), ["de_dust2"])
            s = sp.session("de_dust2", out, laps=1, per_spot=2)
            self.assertEqual((s["laps"], s["per_spot"], len(s["spots"])), (1, 2, 1))

    def test_write_loads_matches_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(sp.setups, "load_matches", return_value=[]) as load:
            self.assertEqual(sp.write(None, Path(tmp)), [])
            load.assert_called_once()

    def test_main_prints_files(self) -> None:
        with mock.patch.object(sp, "write", return_value=[Path("/x/a.json")]), mock.patch("builtins.print") as pr:
            sp.main()
        pr.assert_called_once_with(Path("/x/a.json"))


def spray(hits: int, bullets: int = 10, weapon: str = "weapon_ak47", t: float = 100.0) -> dict:
    return {"t": t, "weapon": weapon, "bullets": bullets, "hits": hits, "hits_first10": min(hits, 10),
            "hits_of_10": round(hits * 10 / bullets)}


class ScoreTest(unittest.TestCase):
    def test_median_over_full_sprays(self) -> None:
        rs = [spray(h) for h in (5, 6, 7, 8, 9)] + [spray(2, bullets=4), spray(10, weapon="weapon_m4a1")]
        g = sp.score(rs)
        self.assertEqual(g["sprays"], 6)          # the 4-bullet burst is not a spray
        self.assertEqual((g["hits_first10"], g["hits_of_10"]), (7.5, 7.5))
        self.assertEqual(g["per_gun"], {"weapon_ak47": 7, "weapon_m4a1": 10})

    def test_the_first_10_bullets_are_the_metric(self) -> None:
        # review 1797521996: 7 of the first 10 FAMAS bullets, 8 of the whole 25 (3 of 10)
        rs = [{"t": 1.0, "weapon": "weapon_famas", "result": "spray", "bullets": 25, "hits": 8, "tens": [7, 1, 0],
               "hits_first10": 7, "hits_of_10": 3}] * 4
        rs.append({k: v for k, v in rs[0].items() if k != "hits_first10"} | {"tens": [9, 2, 1], "hits_of_10": 5})
        g = sp.score(rs)  # the last row is from before hits_first10: its tens[0]
        self.assertEqual((g["hits_first10"], g["hits_of_10"], g["per_spray"], g["per_spray_mag"]), (7, 3, [7, 7, 7, 7, 9], [3, 3, 3, 3, 5]))
        self.assertEqual(g["per_gun"], {"weapon_famas": 7})
        self.assertEqual(sp.score([{"t": 1.0, "bullets": 10, "hits_of_10": 6}])["per_spray"], [6])  # no tens either
        name = "its first 10 bullets were scored for the gate"
        self.assertTrue(dict(sp.test_checks(rs[:1]))[name])
        self.assertFalse(dict(sp.test_checks(rs[4:]))[name])

    def test_only_whole_magazines_count(self) -> None:
        rs = [spray(h) | {"result": "spray", "speed": 0.4, "perfect": h == 9} for h in (5, 7, 9, 8, 6)]
        rs += [{"t": 100.0, "weapon": "weapon_ak47", "result": "released", "bullets": 14, "hits": 9},
               spray(10) | {"result": "burst"}, spray(0, bullets=25) | {"result": "blocked", "short": 25, "held_off": 2}]
        g = sp.score(rs)
        self.assertEqual((g["sprays"], g["hits_of_10"], g["released"], g["perfect"], g["blocked"], g["held_off"]), (5, 7, 1, 1, 1, 2))
        self.assertEqual(g["speed"], {"weapon_ak47": 0.4})

    def test_spot_sight_check(self) -> None:
        full = {"result": "spray", "hits": 3}
        for sight, ok in (("clear", True), ("door", True), ("nudged", True), ("blocked", False), ("untraced", False), (None, False)):
            self.assertEqual(dict(sp.test_checks([full | {"sight": sight}]))["its spot's line of sight to the bot was traced and found"], ok)

    def test_held_off_check(self) -> None:
        name = "a hold from too close was held off before its first bullet"
        for row, ok in (({"result": "spray", "held_off": 1}, True), ({"result": "released", "held_off": 2}, True),
                        ({"result": "moved", "held_off": 1}, False), ({"result": "spray", "held_off": 0}, False),
                        ({"result": "spray"}, False)):
            self.assertEqual(dict(sp.test_checks([row]))[name], ok, row)

    def test_angle_check(self) -> None:
        name = "its bullets were judged in degrees from his eye (cone, within), other reps not"
        full = {"result": "spray", "bullets": 30, "within": 12, "perfect": False, "cone": 1.36}
        for rows, ok in (([full], True), ([full, {"result": "moved"}], True), ([full | {"cone": 0}], False),
                         ([full | {"within": 31}], False), ([{k: v for k, v in full.items() if k != "within"}], False),
                         ([full, {"result": "moved", "within": 25, "perfect": False}], False)):
            self.assertEqual(dict(sp.test_checks(rows))[name], ok, rows)

    def test_few_sprays_until_the_end(self) -> None:
        rs = [spray(8), spray(6)]
        self.assertIsNone(sp.score(rs)["hits_first10"])
        g = sp.score(rs + [{"t": 200.0, "event": "complete"}])
        self.assertEqual((g["hits_first10"], g["hits_of_10"]), (7.0, 7.0))
        self.assertTrue(g["complete"])

    def test_nothing_and_windows(self) -> None:
        self.assertIsNone(sp.score([{"t": 1.0, "event": "timeup"}])["hits_of_10"])
        rs = [{"t": 1.0, "hits_of_10": 5, "bullets": 10}]  # no weapon logged
        self.assertEqual(sp.score(rs, wins=[(0.0, 2.0)])["per_gun"], {"?": 5})
        self.assertEqual(sp.score(rs, wins=[(50.0, 60.0)])["sprays"], 0)


if __name__ == "__main__":
    unittest.main()
