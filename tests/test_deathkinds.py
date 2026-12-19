"""coach.deathkinds: every reason the demo shows for a death or a missed trade."""
from __future__ import annotations

import unittest

import pandas as pd

from coach import deathkinds as K
from tests.test_deathctx import trace

ME, FOE = "1", "9"


def row(tick: int, place: object = "Mid", killer: object = FOE, kteam: int = 2, weapon: str = "ak47", rnd: int = 0) -> dict:
    return {"tick": tick, "total_rounds_played": rnd, "user_last_place_name": place, "weapon": weapon,
            "attacker_steamid": killer, "attacker_team_num": kteam, "user_steamid": ME, "user_team_num": 3}


def one(r: dict, ctx: dict | None = None, tr: dict | None = None, opening: bool = False, thrown: int = 0,
        where: tuple = (1, 1)) -> dict:
    return K.death(next(pd.DataFrame([r]).itertuples()), ctx or {}, tr, opening, thrown, where)


class DeathTest(unittest.TestCase):
    def test_aim_reasons(self) -> None:
        m = one(row(100), tr=trace([-0.5], [-0.3], step=10))  # fired first, 160 u/s
        self.assertEqual(set(m["reasons"]), {"moving", "first_lost"})
        self.assertIn("160 u/s", m["reasons"]["moving"])
        self.assertEqual(m["score"]["first_lost"], 0.2)
        far = trace([], [-0.5])
        for f in far["frames"]:
            f["me"][3] = 40.0
        self.assertEqual(set(one(row(100), tr=far)["reasons"]), {"crosshair", "caught"})
        for f in far["frames"]:
            f["me"][3] = 160.0
        self.assertEqual(one(row(100), tr=far)["reasons"]["flank"], "shot from an angle you didn't watch: 160° from where you looked")

    def test_duel_and_other(self) -> None:
        self.assertEqual(one(row(100), tr=trace([-0.5], [-0.5]))["reasons"],
                         {"duel": "even duel lost: you were still (0 u/s) and 0° off him"})
        self.assertEqual(one(row(100), tr=trace([], []))["reasons"], {"duel": "duel lost with no clear mistake"})
        self.assertEqual(one(row(100))["reasons"], {"other": "killed by ak47"})
        for r in (row(1, killer=None), row(1, killer=ME), row(1, kteam=3)):
            self.assertEqual(list(one(r, {"mate_dist": 5000})["reasons"]), ["other"])

    def test_context_reasons(self) -> None:
        ctx = {"mate_dist": 1500, "seen_by": 3, "nades": ["flashbang", "HE"], "won": False}
        m = one(row(100, place="UpperTunnel"), ctx, opening=True, where=(2, 3))
        self.assertEqual(m["reasons"], {
            "alone": "died alone: nearest teammate 1500 u away",
            "crossfire": "3 enemies had you in sight: open to 3 angles at once",
            "spot": "2nd of your 3 deaths at Upper Tunnel this match",
            "utility": "died holding 2 grenades you never threw: flashbang, HE",
            "opening": "lost the opening duel: your team played 4 v 5 from there"})
        self.assertEqual((m["won"], m["round"], m["place"], m["score"]["utility"]), (False, 1, "UpperTunnel", 3))
        m = one(row(100, place=float("nan")), {"nades": ["smoke"]}, thrown=2)
        self.assertEqual((m["place"], m["reasons"]["utility"]), (None, "died with smoke still unthrown (2 thrown before)"))
        self.assertEqual([K._nth(n) for n in (1, 2, 3, 4, 11, 21)], ["1st", "2nd", "3rd", "4th", "11th", "21st"])

    def test_trade_and_moments(self) -> None:
        c = {"tick": 50, "round": 0, "place": "A", "killer": {"weapon": "awp"}, "outcome": "missed", "seen_s": 1.25,
             "dist": 300, "killer_dist": 900}
        t = K.trade(c)
        self.assertEqual((t["round"], t["score"], t["killer_weapon"]), (1, {"trade": -300}, "awp"))
        self.assertIn("in sight 1.2 s after", t["reasons"]["trade"])
        self.assertIn("in sight at once", K.trade(c | {"seen_s": 0.0})["reasons"]["trade"])
        df = pd.DataFrame([row(300, place="B"), row(100, place="B")])
        throws = [{"round": 0, "tick": 90}, {"round": 0, "tick": 200}, {"round": 1, "tick": 10}]
        ms = K.moments(df, {100: {"nades": ["HE"]}}, [{"tick": 100}, {"tick": 300, "trace": trace([-0.5], [-0.5])}],
                       {300}, [c, c | {"outcome": "traded"}, c | {"seen_s": None}], throws)
        self.assertEqual([m["tick"] for m in ms], [50, 100, 300])
        self.assertEqual(ms[1]["reasons"]["utility"], "died with HE still unthrown (1 thrown before)")
        self.assertEqual(list(ms[2]["reasons"]), ["opening"])


if __name__ == "__main__":
    unittest.main()
