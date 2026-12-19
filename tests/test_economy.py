"""coach.economy: the buys of a match and the economy kinds of its moments."""
from __future__ import annotations

import unittest

import pandas as pd

from coach import economy as E
from coach import roundguide, roundkinds

ME, M1, M2, M3, FOE = "1", "2", "3", "4", "9"


def row(t: int, sid: str, buy: int, start: int, team: int = 3, spent: int = 0, left: int = 0, had: int = 0) -> dict:
    return {"tick": t, "steamid": sid, "current_equip_value": buy, "start_balance": start, "balance": left,
            "cash_spent_this_round": spent, "round_start_equip_value": had, "team_num": team}


def rnd(r: int, start: int = 4000, spent: int = 0, buy: int = 200, left: int = 0, mates=((200, 1400),) * 3,
        dropped: int = 0) -> dict:
    return {"round": r, "side": "CT", "tick": 100 * r, "start": start, "spent": spent, "buy": buy, "left": left,
            "kind": E.kind(buy), "dropped": dropped, "mates": [list(m) for m in mates], "foes": {FOE: 800}}


class RoundsTest(unittest.TestCase):
    def test_rounds(self) -> None:
        f = pd.DataFrame([row(500, ME, 4300, 4250, spent=5100, left=150, had=200), row(500, ME, 1, 1),
                          row(500, M1, 900, 800), row(500, FOE, 850, 800, team=2),
                          row(900, M1, 200, 800), row(700, FOE, 1, 1, team=2), row(200, ME, 5, 5),
                          {**row(300, ME, 800, 800), "current_equip_value": None}])
        buys = pd.DataFrame({"tick": [300, 500, 700, 200], "total_rounds_played": [0, 1, 2, 0]})  # 200: restarted
        got = E.rounds(f, buys, ME)
        self.assertEqual([r["round"] for r in got], [1, 2])  # tick 700: no frame of him; 900: no buy
        self.assertEqual(got[1], {"round": 2, "side": "CT", "tick": 500, "start": 4250, "spent": 5100, "buy": 4300,
                                  "left": 150, "kind": "full", "dropped": 1000, "mates": [[900, 800]],
                                  "foes": {FOE: 850}})
        self.assertEqual((got[0]["buy"], got[0]["kind"], got[0]["dropped"]), (0, "eco", 0))
        self.assertEqual([E.kind(v) for v in (1499, 1500, 3699, 3700)], ["eco", "force", "force", "full"])

    def test_numbers(self) -> None:
        buys = pd.DataFrame({"tick": [50, 300, 500, 900], "total_rounds_played": [0, 1, 1, 2]})
        freeze = pd.DataFrame({"tick": [200, 400, 800], "total_rounds_played": [0, 2, 2]})
        # 50: no freeze end before it; 500: round 2 ended in buy time, the freeze end says round 3
        self.assertEqual(E.numbers(buys, freeze), {50: 1, 300: 1, 500: 3, 900: 3})
        self.assertEqual(E.numbers(buys, None), {50: 1, 300: 2, 500: 2, 900: 3})


class BuyTest(unittest.TestCase):
    def test_out_of_sync(self) -> None:
        alone = E.buy(rnd(4, spent=4100, buy=4300), False)
        self.assertEqual((alone["reasons"], alone["round"], alone["won"]),
                         ({"buy_alone": "you full-bought ($4100) while 3 of 3 teammates saved"}, 4, False))
        self.assertIn("forced", E.buy(rnd(4, spent=2500, buy=2700), None)["reasons"]["buy_alone"])
        rich = ((4100, 4500),) * 3
        save = E.buy(rnd(5, start=5000, mates=rich), True)
        self.assertEqual(save["reasons"], {"save_alone": "you saved with $5000 while 3 of 3 teammates full-bought"})
        self.assertIsNone(E.buy(rnd(5, start=3000, mates=rich), None))  # no money for a full buy
        self.assertIsNone(E.buy(rnd(1, start=800, spent=650, buy=850), None))  # a pistol round
        self.assertIsNone(E.buy(rnd(4, spent=4100, buy=4300, mates=((200, 1400),)), None))  # 1 mate left
        self.assertIsNone(E.buy(rnd(6, spent=4100, buy=4300, mates=rich), None))  # in sync

    def test_no_drop(self) -> None:
        mates = ((4100, 4500), (4300, 4800), (200, 1900))
        got = E.buy(rnd(7, buy=4300, spent=3000, left=5000, mates=mates), None)
        self.assertEqual(got["reasons"]["no_drop"],
                         "you kept $5000 while a teammate with $1900 saved beside 2 buying: a drop gets him a rifle")
        self.assertEqual(got["eco"]["mates"], [[4100, 4500], [4300, 4800], [200, 1900]])
        self.assertIsNone(E.buy(rnd(7, buy=4300, spent=3000, left=5000, mates=mates, dropped=3000), None))
        self.assertIsNone(E.buy(rnd(7, buy=4300, spent=3000, left=3000, mates=mates), None))


def moment(tick: int, r: int, won: bool | None = False) -> dict:
    return {"tick": tick, "round": r, "won": won, "reasons": {}, "score": {}}


class AddTest(unittest.TestCase):
    def test_death_kinds(self) -> None:
        rs = [rnd(2, buy=4300), rnd(3, start=1900, buy=4300, spent=4100), {**rnd(4, buy=5000), "side": "T"}]
        ms = [moment(250, 2), moment(350, 3), moment(450, 4, None), moment(460, 9), moment(470, 2)]
        ctx = {250: {"equip": 4300, "mates_alive": 0, "foes_alive": 3}, 350: {"equip": 900},
               450: {"equip": 5000, "mates_alive": 4, "foes_alive": 2}, 470: {}}
        got = E.add(ms, rs, ctx, {250: FOE, 350: FOE, 450: FOE, 460: FOE, 470: FOE}, {2: "T", 3: "T"})
        self.assertEqual([m["tick"] for m in got], [250, 300, 350, 450, 460, 470])  # round 3's buy among them
        lost = got[0]
        self.assertEqual(lost["reasons"]["save"], "died with $4300 of gear at 1 v 3 in a round you lost: saved, "
                                                  "it was your next buy; you started the next round with $1900")
        self.assertEqual(lost["reasons"]["anti_eco"], "died with $4300 of gear to an enemy on a $800 buy: an eco's kill")
        self.assertEqual((lost["score"], lost["eco"]["alive"], lost["eco"]["next_start"]),
                         ({"save": 4300, "anti_eco": 3500}, [0, 3], 1900))
        self.assertEqual((got[1]["won"], list(got[1]["reasons"])), (False, ["buy_alone"]))
        self.assertEqual(got[2]["reasons"], {})  # a cheap death
        self.assertEqual((list(got[3]["reasons"]), got[3]["eco"]["next_start"]), (["anti_eco"], None))
        self.assertNotIn("eco", got[4])  # no round of buys
        self.assertNotIn("eco", got[5])  # no frame of him

    def test_no_killer_buy(self) -> None:
        m = moment(250, 2)
        E.death(m, rnd(2), {"equip": 4300, "mates_alive": 3, "foes_alive": 2}, "77", None)
        self.assertEqual((m["reasons"], m["eco"]["killer_buy"]), ({}, None))


def flag(kind: str, eco: dict) -> dict:
    return {"kind": kind, "round": 4, "tick": 80, "death_tick": 400, "eco": eco, "mate_dist": 300, "why": "x"}


class GuideTest(unittest.TestCase):
    def test_round_buys(self) -> None:
        eco = {"start": 4000, "spent": 4100, "buy": 4300, "left": 150, "mates": [[200, 1400], [900, 1900]]}
        g = roundguide.guide({}, flag("buy_alone", eco))
        self.assertEqual(g["jumps"][0]["cmd"], f"demo_gototick {400 - 18 * 64}; demo_pause")
        self.assertEqual([q["answer"] for q in g["questions"]], [2, None])
        self.assertEqual(g["facts"]["team"], [200, 900])
        self.assertIn("$200, $900", g["questions"][0]["hint"])
        self.assertEqual(roundkinds.buy(flag("save_alone", eco))["questions"][1]["answer"], 0)
        drop = roundkinds.buy(flag("no_drop", eco))
        self.assertEqual([q["answer"] for q in drop["questions"]], [1, 0])
        self.assertIn("$1400, $1900", drop["questions"][1]["hint"])
        self.assertEqual(roundkinds.buy({"kind": "no_drop"})["facts"]["team"], [])
        self.assertIn("none", roundkinds.buy({"kind": "buy_alone"})["questions"][0]["why"])

    def test_death_questions(self) -> None:
        eco = {"gear": 4300, "alive": [0, 3], "next_start": 1900, "killer_buy": 800}
        qs: list[dict] = []
        roundkinds.ask(flag("save", eco), None, {}, qs, 1)
        self.assertEqual([q["answer"] for q in qs], [2, None, 0])  # then the nearest mate
        self.assertIn("$1900", qs[1]["hint"])
        for alive, want in (([3, 1], 0), ([1, 2], 1)):
            self.assertEqual(roundkinds._alive({"alive": alive})[0]["answer"], want)
        self.assertEqual(roundkinds._alive({}), [])
        self.assertEqual(len(roundkinds._economy("save", {"gear": 1})), 1)
        qs = []
        roundkinds.ask(flag("anti_eco", eco), None, {}, qs, 1)
        self.assertEqual([q["answer"] for q in qs][:2], [2, None])
        self.assertEqual(roundkinds._economy("anti_eco", {"killer_buy": 1800})[0]["answer"], 1)


if __name__ == "__main__":
    unittest.main()
