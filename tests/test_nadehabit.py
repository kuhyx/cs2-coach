"""coach.nadehabit: one habit spot is one spot; the book lineups he throws in matches come first."""
from __future__ import annotations

import unittest

from coach import nadedrill as nd
from coach import nadehabit as H
from coach import nadeplan as P


def throw(x: float, side: str = "T", nade: str = "smokegrenade") -> dict:
    return {"nade": nade, "side": side, "land": [x, 0.0, 0.0], "from": [0.0, 0.0, 0.0, 90.0, 0.0],
            "place": "BombsiteB"}


class MergeTest(unittest.TestCase):
    def test_two_habit_groups_90_u_apart_give_one_spot(self) -> None:
        """Review 1797577730: two "T smoke from Bombsite B" spots, targets about 90 u apart."""
        ts = [throw(x) for x in (0.0, 10.0, 20.0, 100.0, 100.0, 100.0)]   # two groups by LAND_R, means 90 u apart
        gs = nd.groups(ts)
        self.assertEqual([len(g) for g in gs], [6])
        out = nd.spots([{"map": "de_dust2", "throws": ts}], {}, {})["de_dust2"]
        self.assertEqual([(s["label"], s["count"], s["land"]) for s in out],
                         [("T smoke from Bombsite B", 6, [55.0, 0.0, 0.0])])

    def test_what_stays_apart(self) -> None:
        far = [throw(x) for x in (0.0, 0.0, 0.0, 200.0, 200.0, 200.0)]   # 200 u: past 1.5 x 90
        self.assertEqual([len(g) for g in nd.groups(far)], [3, 3])
        small = [throw(x) for x in (0.0, 0.0, 0.0, 130.0, 130.0)]       # 2 throws: no habit, left alone
        self.assertEqual([len(g) for g in nd.groups(small)], [3, 2])
        sides = [throw(0.0)] * 3 + [throw(130.0, "CT")] * 3
        self.assertEqual([len(g) for g in nd.groups(sides)], [3, 3])
        kinds = [throw(0.0)] * 3 + [throw(130.0, nade="incgrenade")] * 3
        self.assertEqual([len(g) for g in nd.groups(kinds)], [3, 3])

    def test_chained_merge(self) -> None:
        """Three groups, each near the next: one spot (the mean moves as they join)."""
        ts = [throw(x) for x in (0.0,) * 3 + (100.0,) * 3 + (180.0,) * 3]
        self.assertEqual([len(g) for g in H.merge(nd.groups(ts[:3]) + nd.groups(ts[3:6]) + nd.groups(ts[6:]), 3)], [9])


class NearTest(unittest.TestCase):
    def test_near(self) -> None:
        habit = {"source": "demo", "count": 4, "nade": "smokegrenade", "side": "T", "land": [0.0, 0.0, 0.0], "radius": 90.0}
        def b(label, x, side="T", nade="smokegrenade"):
            return {"label": label, "nade": nade, "side": side, "land": [x, 0.0, 0.0]}
        book = [b("in", 130.0), b("out", 140.0), b("ct", 10.0, "CT"), b("molly", 10.0, nade="molotov"),
                b("any side", 10.0, None), {"label": "no land", "nade": "smokegrenade", "side": "T"}]
        few = habit | {"count": 2}
        more = habit | {"count": 7, "land": [100.0, 0.0, 0.0]}
        self.assertEqual(H.near(book, [habit, few, {"source": "demo", "count": 5}, habit | {"source": "book"}], 3),
                         {"in": 4, "any side": 4})
        self.assertEqual(H.near(book, [habit, more], 3), {"in": 7, "out": 7, "any side": 7})


class PlanTest(unittest.TestCase):
    def test_his_match_lineups_first_among_the_new(self) -> None:
        def s(label, x, nade="smokegrenade", how="throw"):
            return {"label": label, "source": "book", "difficulty": "medium", "side": "T", "nade": nade,
                    "callout": label.upper(), "land": [x, 0.0, 0.0], "how": how}
        habit = {"label": "T smoke from B", "source": "demo", "count": 3, "nade": "smokegrenade", "side": "T",
                 "land": [1000.0, 0.0, 0.0], "radius": 90.0}
        ss = [s("a", 0.0), s("b", 0.0, "flashbang"), s("doors", 1100.0), s("jump", 1000.0, how="jumpthrow"), habit]
        got = P.plan(ss, [], size=3)
        self.assertEqual([(x["label"], x.get("habit")) for x in got], [("doors", 3), ("a", None), ("b", None)])
        self.assertEqual(got[0]["callout"], "Smoke: DOORS")   # the call line as it is (the HUD budget)
        self.assertEqual(P.counts(got), {"spots": 3, "going": 0, "new": 3, "review": 0, "habit": 1})
        self.assertNotIn("habit", P.counts(got[1:]))


if __name__ == "__main__":
    unittest.main()
