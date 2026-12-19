"""coach.analyze reads the buys (coach.economy) at each buytime_ended, from a mocked parser."""
from __future__ import annotations

import unittest
from unittest import mock

import pandas as pd

from coach import analyze as A
from coach import economy as E
from tests import test_demo_analyze as T


def live(ticks: list[int], rounds: list[int]) -> pd.DataFrame:
    return pd.DataFrame({"tick": ticks, "total_rounds_played": rounds, "is_warmup_period": [False] * len(ticks)})


class Buys(T.FakeParser):
    def parse_events(self, names, other=None) -> list:
        super().parse_events(names, other)
        return [("buytime_ended", live([1500, 2500], [1, 2])), ("round_freeze_end", live([1400, 2400], [1, 2]))]

    def parse_ticks(self, fields, ticks=None, players=None) -> pd.DataFrame:
        if fields != E.FIELDS:  # coach.deathctx's: he died with a rifle
            return super().parse_ticks(fields, ticks, players).assign(current_equip_value=4300)
        self.tick_calls.append((fields, ticks))
        return pd.DataFrame([{"tick": t, "steamid": int(s), "current_equip_value": 4300 if s == T.ME else 200,
                              "start_balance": 4000, "balance": 0, "cash_spent_this_round": 4100 if s == T.ME else 0,
                              "round_start_equip_value": 200, "team_num": T.TEAM[s]}
                             for t in ticks for s in (T.ME, T.MATE, T.E1)])


class EconomyTest(unittest.TestCase):
    setUp, run_analyze = T.AnalyzeTest.setUp, T.AnalyzeTest.run_analyze  # not his reports, nor his plan

    def test_buys(self) -> None:
        with mock.patch.object(T, "FakeParser", Buys):
            r, _, calls = self.run_analyze(T.ME)
        self.assertIn("buytime_ended", self.made[0].events_asked)
        self.assertIn((E.FIELDS, [1500, 2500]), calls)
        self.assertEqual([(e["round"], e["kind"], e["mates"], e["foes"]) for e in r["economy"]],
                         [(2, "full", [[200, 4000]], {T.E1: 200}), (3, "full", [[200, 4000]], {T.E1: 200})])
        eco = next(f for f in r["flagged_rounds"] if f["death_tick"] == 2100)  # his rifle to E1's $200
        self.assertEqual((eco["kind"], eco["eco"]["killer_buy"], eco["eco"]["gear"]), ("anti_eco", 200, 4300))
        self.assertEqual(r["death_kinds"]["anti_eco"], 1)


if __name__ == "__main__":
    unittest.main()
