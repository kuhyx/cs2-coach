"""The trade drill's headshot flinch (review 1797711430, idea 1797711430-4): coach.tradeflinch, its rule as
TradeDrill.Flinch.cs."""
from __future__ import annotations

import unittest

from coach import tradedrill as T
from coach import tradeflinch as L
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "TradeDrill"


def rep(result: str = "lost", flinch: bool = False, shot: float | None = None, hp: int | None = None, **kw: object) -> dict:
    return {"result": result, "flinch": flinch, "flinch_shot_s": shot, "killer_hp_after": hp, "followup_s": None} | kw


class ChecksTest(unittest.TestCase):
    def test_rows(self) -> None:
        good = [rep(), rep("traded", True, None, 7), rep("lost", True, 0.2, 7), rep("lost", True, 0.19, 7),
                rep("lost_hit", True, 0.31, 7, test_follow=True)]
        self.assertTrue(all(dict(L.checks(good)).values()))
        self.assertFalse(any(dict(L.checks([])).values()))
        for bad in ({"result": "lost"}, rep(flinch=None), rep(shot=0.3), rep(flinch=True, hp=None), rep(flinch=True, hp=7, shot=0.1),
                    rep(flinch=True, hp=7, shot="x"), {k: v for k, v in rep().items() if k != "flinch_shot_s"}):
            self.assertFalse(dict(L.checks([rep(), bad]))[L.LOGGED], bad)

    def test_the_staged_rep_flinches(self) -> None:
        staged = rep("lost_hit", True, 0.3, 6, test_follow=True)
        self.assertTrue(dict(L.checks([rep(), staged]))[L.STAGED])
        self.assertFalse(dict(L.checks([rep(), staged | {"flinch": False, "flinch_shot_s": None}]))[L.STAGED])
        self.assertFalse(dict(L.checks([rep(), rep(test_follow=True)]))[L.STAGED])  # no hit: nothing staged
        self.assertTrue({L.LOGGED, L.STAGED} <= set(dict(T.test_checks([]))))

    def test_score(self) -> None:
        g = T.score([rep("lost", True, 0.3, 5), rep("lost_hit", True, 0.3, 5), rep("traded", True, None, 5), rep("lost")])
        self.assertEqual((g["flinches"], g["flinch_lost"]), (3, 2))
        self.assertEqual(L.score([rep()]), {"flinches": 0, "flinch_lost": 0})


class PluginTest(unittest.TestCase):
    def test_the_plugins_rule(self) -> None:
        cs = (PLUGIN / "TradeDrill.Flinch.cs").read_text()
        self.assertIn(f"FlinchS = {L.FLINCH_S:g}f;", cs)
        self.assertIn('["flinch"] = _flinch, ["flinch_shot_s"] = FollowupS(_flinchAt, _flinchShot),', cs)
        self.assertIn("group == HeadGroup || testFollow", cs)
        self.assertIn("NextPrimaryAttackTick", cs)
        late = (PLUGIN / "TradeDrill.Late.cs").read_text()
        for line in ("LoadFlinch();", "ResetFlinch();", ".Concat(FlinchFields())"):
            self.assertIn(line, late)


if __name__ == "__main__":
    unittest.main()
