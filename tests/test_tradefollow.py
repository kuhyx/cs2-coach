"""The trade drill's follow-up shot after a hit that doesn't kill (review 1797609176): coach.tradefollow, its rule as
TradeDrill.Follow.cs."""
from __future__ import annotations

import unittest

from coach import review, tradeframes, tradeshots
from coach import tradedrill as T
from coach import tradefollow as F
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "TradeDrill"


def rep(result: str, hp: int | None = None, f: float | None = None, hits: int = 1, weapon: str = "weapon_p250") -> dict:
    return {"result": result, "traded": result == "traded", "killer_hp_after": hp, "followup_s": f, "my_hits": hits,
            "weapon": weapon, "flinch": False, "flinch_shot_s": None}


class ScoreTest(unittest.TestCase):
    def test_lost_hit_apart_and_the_median_follow_up(self) -> None:
        g = T.score([rep(F.LOST_HIT, 6), rep("lost", 30, 0.2), rep("traded", 40, 0.4), rep("lost"), rep("traded")])
        self.assertEqual((g["lost_hit"], g["hits_alive"], g["followup_s"]), (1, 3, 0.3))
        self.assertEqual(g["results"][F.LOST_HIT], 1)
        self.assertEqual(F.follow_score([rep("lost")]), {"lost_hit": 0, "hits_alive": 0, "followup_s": None, "flinches": 0, "flinch_lost": 0,
                                                    "by_gun": {}})

    def test_a_lost_hit_is_a_failed_rep_and_a_loss_with_hits(self) -> None:
        self.assertIn(F.LOST_HIT, review.FAIL)
        self.assertEqual(tradeframes.tier(rep(F.LOST_HIT, 6), 0.5), 1)


class ChecksTest(unittest.TestCase):
    def test_the_self_tests_checks(self) -> None:
        staged = rep(F.LOST_HIT, 6, 1.1) | {"test_follow": True, "flinch": True, "flinch_shot_s": 0.22}
        good = [rep("traded"), rep("lost"), rep("lost", 30, 0.25), rep("lost", 30, None, weapon="weapon_awp"),
                rep("traded", 20, 0.1), staged, rep(F.LOST_HIT, 400) | {"test_follow": True, "flinch": True}]
        apart = (tradeshots.LOGGED, tradeshots.RULE, tradeshots.STAGED, tradeshots.BURST)  # tests/test_tradeshots.py
        self.assertTrue(all(ok for k, ok in F.checks(good) if k not in apart))
        self.assertFalse(any(dict(F.checks([])).values()))
        for bad in ({"result": "lost"}, rep("lost", None, 0.2), rep("lost", 0, 0.1), rep("lost", 30, 0.1, hits=0),
                    rep("lost", 30, 0.0), rep("lost", 30, 0.3), rep("lost", 30, None), rep(F.LOST_HIT)):
            self.assertFalse(dict(F.checks([rep("traded"), bad]))[F.LOGGED], bad)
        self.assertFalse(dict(F.checks([rep(F.LOST_HIT, 6, 1.1)]))[F.STAGED])  # not the staged rep
        self.assertFalse(dict(F.checks([staged | {"followup_s": 0.2}]))[F.STAGED])  # followed up in time
        self.assertFalse(dict(F.checks([rep("lost")]))[F.STAGED])  # none ended lost_hit
        self.assertTrue({F.LOGGED, F.STAGED} <= set(dict(T.test_checks([]))))


class PluginTest(unittest.TestCase):
    def test_the_plugins_rule(self) -> None:
        cs = (PLUGIN / "TradeDrill.Follow.cs").read_text()
        self.assertIn(f"FollowS = {F.FOLLOW_S:g}f;", cs)
        self.assertIn(f'LostHit = "{F.LOST_HIT}";', cs)
        self.assertIn("Bolt = { " + ", ".join(f'"{g}"' for g in F.BOLT) + " };", cs)
        self.assertIn('["killer_hp_after"] = _killerHpAfter, ["followup_s"] = FollowupS(_hitAt, _followAt),', cs)
        main = (PLUGIN / "TradeDrill.cs").read_text()
        for line in ("NoteHit(e.Health, e.Hitgroup);", "EndRep(Lost());", "LostHit => FollowText(),", 'result is LostHit or BlindFire ? "" : StopText()'):
            self.assertIn(line, main)
        late = (PLUGIN / "TradeDrill.Late.cs").read_text()
        for line in ("ResetFollow();", "NoteFollow();", ".Concat(FollowFields())"):
            self.assertIn(line, late)


if __name__ == "__main__":
    unittest.main()
