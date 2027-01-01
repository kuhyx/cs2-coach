import unittest

import pandas as pd

from coach import peekother
from coach.peekother import WRONG


class Parser:
    def __init__(self, rows):
        self.rows, self.asked = rows, []

    def parse_ticks(self, fields, players=None, ticks=None):
        self.asked.append((fields, players, ticks))
        return self.rows if not callable(self.rows) else self.rows(ticks)


def frame(ticks, sid, x, y, team=2, alive=True, yaw=0.0):
    return [{"tick": t, "steamid": sid, "X": x, "Y": y, "Z": 0.0, "yaw": yaw, "pitch": 0.0, "team_num": team, "is_alive": alive}
            for t in ticks]


class Add(unittest.TestCase):
    END = 1000

    def duels(self):
        return [{"tick": self.END, "killer": 7, "trace": {}}, {"tick": 50}]

    def test_picks_the_enemy_nearest_his_crosshair(self):
        ts = range(self.END - 256, self.END + 1, 4)
        late = [t for t in ts if t > self.END - 100]
        rows = frame(ts, 1, 0, 0, team=3)  # me (int steamid: made str), looking along +x
        rows += frame(ts, 7, 100, 0)  # the killer, straight ahead: never picked
        rows += frame(ts, 8, 100, 40)  # 21.8 deg off
        rows += frame(ts, 9, 100, 10, alive=False) + frame(ts, 10, 100, 5, team=3) + frame(ts, 11, 100, 1, team=0)
        rows += frame(ts, 12, -100, 0)  # behind him
        rows += frame([t for t in ts if t not in late], 13, 100, 20) + frame(late, 13, 100, 20, alive=False)  # 11.3 deg, then dead
        p = Parser(pd.DataFrame([r for r in rows if not (r["steamid"] == 1 and r["tick"] == late[0])]))  # a tick without me
        ds = self.duels()
        peekother.add(p, ds, "1")
        fields, players, ticks = p.asked[0]
        self.assertEqual((fields[-2:], players, ticks[0], ticks[-1]), (["team_num", "is_alive"], None, self.END - 256, self.END))
        o = ds[0]["trace"]["other"]
        self.assertEqual(o[0], [-4.0, 100.0, 20.0, 0.0, 0.0, 0.0])  # 13 while alive: the smallest angle in the last 3 s
        self.assertEqual(len(o), len(ts) - len(late))
        self.assertNotIn("trace", ds[1])

    def test_none_without_a_second_enemy(self):
        ts = range(self.END - 256, self.END + 1, 4)
        for rows in (frame(ts, "1", 0, 0, team=3) + frame(ts, "8", 0, 100),  # 90 deg off
                     frame(ts, "1", 0, 0, team=3) + frame([self.END - 8], "8", 100, 0)):  # one frame only
            ds = self.duels()
            peekother.add(Parser(pd.DataFrame(rows)), ds, "1")
            self.assertIsNone(ds[0]["trace"]["other"])

    def test_no_parse(self):
        for rows in (None, pd.DataFrame(), pd.DataFrame([{"tick": 1, "steamid": "1"}])):
            ds = self.duels()
            peekother.add(Parser(rows), ds, "1")
            self.assertIsNone(ds[0]["trace"]["other"])
        p = Parser(None)
        peekother.add(p, [{"tick": 5}], "1")
        self.assertEqual(p.asked, [])

    def test_wraps_the_yaw(self):
        me = {"X": 0, "Y": 0, "yaw": 170.0}
        self.assertAlmostEqual(peekother._off(me, {"X": -100, "Y": -10}), 15.7, 1)


class Spot(unittest.TestCase):
    def test_spot(self):
        o = [[-1, 0, 0, 0, 0, 0], [0, 1, 0, 0, 0, 0]]
        self.assertEqual(peekother.spot({"other": o}), {"other": o})
        for tr in ({}, {"other": None}, {"other": o[:1]}):
            self.assertEqual(peekother.spot(tr), {})


def rep(**kw):
    return {"result": "won", "won": True, "counted": True, "other": False, "first_target": None, "killer_off_deg": 12.5,
            "other_first": False, "other_early": False} | kw


class Checks(unittest.TestCase):
    def ok(self, reps):
        return [ok for _, ok in peekother.checks(reps)]

    def test_names(self):
        self.assertEqual([n for n, _ in peekother.checks([])], [peekother.LOGGED, peekother.RULE, peekother.STAGED, peekother.EARLY])
        self.assertEqual(self.ok([{"result": "lost"}]), [False, False, False, False])

    def test_good(self):
        reps = [rep(), rep(killer_off_deg=None, result="lost", won=False, counted=False),
                rep(other=True, first_target="other", result=WRONG, won=False, counted=False, test_other=True),
                rep(other=True, first_target="killer", other_first=True, counted=False),
                rep(other=True, first_target="other", other_early=True, test_other=True)]  # early: the win counts
        self.assertEqual(self.ok(reps), [True, True, True, True])

    def test_logged_bad(self):
        for bad in (rep(killer_off_deg=200), rep(killer_off_deg=True), rep(killer_off_deg="x"), rep(other=None),
                    rep(other_first=None), rep(first_target="killer"), rep(other=True, first_target="me"),
                    {k: v for k, v in rep().items() if k != "killer_off_deg"},
                    rep(other_early=None), rep(other_early=True)):
            self.assertFalse(self.ok([bad])[0], bad)

    def test_rule_bad(self):
        for bad in (rep(result=WRONG, won=False, counted=False), rep(other=True, first_target="killer", result=WRONG, won=False,
                    counted=False), rep(other=True, first_target="other", result=WRONG, counted=False),
                    rep(other=True, first_target="other", result=WRONG, won=False), rep(other=True, other_first=True),
                    rep(other=True, other_first=True, other_early=True, counted=False)):
            self.assertFalse(self.ok([bad])[1], bad)

    def test_early_needs_the_staged_rep(self):
        early = rep(other=True, other_early=True, test_other=True)
        self.assertTrue(self.ok([early])[3])
        for bad in (early | {"test_other": False}, early | {"other_early": False}, early | {"other_first": True}):
            self.assertFalse(self.ok([bad])[3], bad)

    def test_staged_needs_a_first_target(self):
        self.assertFalse(self.ok([rep(other=True, test_other=True)])[2])
        self.assertFalse(self.ok([rep(other=True, first_target="killer")])[2])


if __name__ == "__main__":
    unittest.main()
