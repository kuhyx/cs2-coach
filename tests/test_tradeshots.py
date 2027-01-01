"""The trade drill's shots and hits and the slow follow-up's word (review 1798832249): coach.tradeshots, its rule as
TradeDrill.Shots.cs."""
from __future__ import annotations

import unittest

from coach import tradedrill as T
from coach import tradefollow as F
from coach import tradeshots as S
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "TradeDrill"


def rep(result: str = "traded", followup: float | None = None, again: float | None = None, **kw: object) -> dict:
    return {"result": result, "traded": result == "traded", "weapon": "weapon_usp_silencer", "first_shot_s": 2.4,
            "shots": [2.4, 2.86], "hits": [[2.4, 35, 1], [2.86, 0, 2]], "my_hits": 2, "killer_hp_after": 35,
            "followup_s": followup, "kill_after_hit_s": 0.46, "bullets_left": 10, "again_s": again,
            "burst": [[2.4, 0, 1, 61], [2.86, 12, 2, 35]]} | kw


def ok(reps: list[dict]) -> dict[str, bool]:
    return dict(S.checks(reps, F.FOLLOW_S, F.BOLT))


class ChecksTest(unittest.TestCase):
    staged = rep(followup=0.46, again=0.46, test_again=True)

    def test_a_good_session(self) -> None:
        empty = rep("missed_unseen", first_shot_s=None, shots=[], hits=[], burst=[], my_hits=0, killer_hp_after=None,
                    kill_after_hit_s=None, bullets_left=None)
        good = [self.staged, rep(followup=0.25), rep("missed_late", 0.31, 0.31, kill_after_hit_s=None), empty,
                rep("lost", 0.4, kill_after_hit_s=None), rep(followup=1.5, weapon="weapon_awp"), rep("traded_held", 0.4)]
        self.assertTrue(all(ok(good).values()))
        self.assertFalse(any(ok([]).values()))
        self.assertTrue({S.LOGGED, S.RULE, S.STAGED, S.BURST} <= set(dict(T.test_checks([]))))

    def test_what_fails(self) -> None:
        for bad in ({"result": "lost"}, rep(shots=[2.86, 2.4], first_shot_s=2.86), rep(first_shot_s=1.0), rep(my_hits=1),
                    rep(hits=[[2.4, 35], [2.9, 0, 1]]), rep(killer_hp_after=None), rep(bullets_left=None),
                    rep(bullets_left=-1), rep(bullets_left=11)):
            self.assertFalse(ok([bad])[S.LOGGED], bad)
        for bad in (rep(followup=0.4), rep(followup=0.2, again=0.2), rep("lost", 0.4, 0.4),
                    rep(followup=0.4, again=0.4, weapon="weapon_ssg08")):
            self.assertFalse(ok([bad])[S.RULE], bad)
        for bad in (rep(followup=0.46, again=0.46), self.staged | {"traded": False}, self.staged | {"shots": [2.4]},
                    self.staged | {"hits": [[2.4, 35, 1], [2.9, 5, 1]]}, self.staged | {"kill_after_hit_s": 0.1}):
            self.assertFalse(ok([bad])[S.STAGED], bad)


    def test_the_burst(self) -> None:
        miss = [2.86, 12, None, None]
        one = [[2.4, 0, 1, 61], miss]
        for good in (rep(burst=one, hits=[[2.4, 35, 1]]), rep(burst=one, knifed=True)):
            self.assertTrue(ok([good])[S.BURST], good)
        for bad in (rep(burst=None), rep(burst=one), rep(burst=[[2.4, 0, 1, 61], [2.9, 0, 2, 35]]),
                    rep(burst=[[2.4, None, 1, 61], [2.86, 0, 2, 35]]), rep(burst=[[2.4, 0, 1, 0], [2.86, 0, 2, 35]]),
                    rep(burst=[[2.4, 0, 1], [2.86, 0, 2]])):
            self.assertFalse(ok([bad])[S.BURST], bad)


class ScoreTest(unittest.TestCase):
    def test_shots_per_kill_and_the_gap_by_gun(self) -> None:
        reps = [rep(), rep(shots=[2.0, 2.2, 2.4], hits=[[2.4, 0, 2]]), rep("lost", shots=[1.0], hits=[]),
                rep("lost", weapon="weapon_p250", shots=[1.0], hits=[]), rep(shots=[]), {"result": "traded"}]
        self.assertEqual(S.score(reps), {"by_gun": {
            "weapon_p250": {"kills": 0, "shots_per_kill": None, "gap_s": None},
            "weapon_usp_silencer": {"kills": 2, "shots_per_kill": 2.5, "gap_s": 0.2}}})
        self.assertEqual(F.follow_score(reps)["by_gun"], S.score(reps)["by_gun"])


class PluginTest(unittest.TestCase):
    def test_the_plugins_rule_and_wiring(self) -> None:
        cs = (PLUGIN / "TradeDrill.Shots.cs").read_text()
        for line in ('result is "traded" or "missed_late" && !Bolt.Contains(weapon) && followup > FollowS', '$"Again {f:0.00}\\n',
                     '["shots"] = _shots.ToArray(), ["hits"] = _hits.ToArray(), ["kill_after_hit_s"]', '["again_s"] = again,',
                     "(_clip, _firedAt) = (c - 1, Server.CurrentTime);",  # his death in that tick keeps it
                     "_firedAt == Server.CurrentTime ? _clip : GunClip(_d.Me()) ?? _clip;"):
            self.assertIn(line, cs)
        late = (PLUGIN / "TradeDrill.Late.cs").read_text()
        for line in ("ResetShots();", "SampleClip();", "_shots.Add(SinceCue());", "NoteClip(e.Userid);", ".Concat(ShotRow(result))",
                     "BurstShot(e.Userid);", '["burst"] = LateBurst()'):
            self.assertIn(line, late)
        self.assertIn("BurstHit(e);", (PLUGIN / "TradeDrill.cs").read_text())
        self.assertIn("(_burst[^1][2], _burst[^1][3]) = (e.Hitgroup, e.DmgHealth);", cs)
        self.assertIn("LogHit(health, group);", (PLUGIN / "TradeDrill.Follow.cs").read_text())
        self.assertIn("_ => AgainText(result),", (PLUGIN / "TradeDrill.Tap.cs").read_text())
        self.assertIn("AgainS(result) == null;", (PLUGIN / "TradeDrill.cs").read_text())


if __name__ == "__main__":
    unittest.main()
