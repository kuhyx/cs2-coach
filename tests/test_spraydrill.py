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
            self.assertEqual((s["laps"], s["per_spot"], s["bullets"], s["min_bullets"], len(s["spots"])), (1, 2, 10, 8, 1))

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
    return {"t": t, "weapon": weapon, "bullets": bullets, "hits": hits, "hits_of_10": round(hits * 10 / bullets)}


class ScoreTest(unittest.TestCase):
    def test_median_over_full_sprays(self) -> None:
        rs = [spray(h) for h in (5, 6, 7, 8, 9)] + [spray(2, bullets=4), spray(10, weapon="weapon_m4a1")]
        g = sp.score(rs)
        self.assertEqual(g["sprays"], 6)          # the 4-bullet burst is not a spray
        self.assertEqual(g["hits_of_10"], 7.5)
        self.assertEqual(g["per_gun"], {"weapon_ak47": 7, "weapon_m4a1": 10})

    def test_few_sprays_until_the_end(self) -> None:
        rs = [spray(8), spray(6)]
        self.assertIsNone(sp.score(rs)["hits_of_10"])
        g = sp.score(rs + [{"t": 200.0, "event": "complete"}])
        self.assertEqual(g["hits_of_10"], 7.0)
        self.assertTrue(g["complete"])

    def test_nothing_and_windows(self) -> None:
        self.assertIsNone(sp.score([{"t": 1.0, "event": "timeup"}])["hits_of_10"])
        rs = [{"t": 1.0, "hits_of_10": 5, "bullets": 10}]  # no weapon logged
        self.assertEqual(sp.score(rs, wins=[(0.0, 2.0)])["per_gun"], {"?": 5})
        self.assertEqual(sp.score(rs, wins=[(50.0, 60.0)])["sprays"], 0)


if __name__ == "__main__":
    unittest.main()
