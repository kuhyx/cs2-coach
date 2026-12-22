"""coach.strafehit: a bot he hit was not unseen (review 1797862536)."""
from __future__ import annotations

import unittest

from coach import strafehit as H, strafeseed
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "StrafeDrill"


def rep(result: str = "won", dmg: object = 100, by: object = "spotted", **kw: object) -> dict:
    return {"spot": 1, "result": result, "dmg_dealt": dmg, "saw_by": by, "saw": by is not None, **kw}


class ChecksTest(unittest.TestCase):
    def ok(self, reps: list[dict]) -> bool:
        [(name, good)] = H.checks(reps)
        self.assertEqual(name, H.SEEN)
        return good

    def test_hit_reps_are_seen(self) -> None:
        self.assertTrue(self.ok([rep(), rep("timeout_alive", 32, "hit"), rep("blocked", 0, None)]))
        self.assertTrue(self.ok([rep(), rep("timeout_unseen", 0, None), rep("lost", 0, "spotted")]))

    def test_what_fails(self) -> None:
        self.assertFalse(self.ok([]))
        self.assertFalse(self.ok([rep("timeout_unseen", 0, None)]))             # no rep hit the bot
        self.assertFalse(self.ok([rep(dmg=True)]))
        self.assertFalse(self.ok([rep(), rep("timeout_unseen", 32, "hit")]))    # a hit rep logged unseen
        self.assertFalse(self.ok([rep(), rep("blocked", 32, "hit")]))
        self.assertFalse(self.ok([rep(), rep("timeout_alive", 32, None)]))      # a hit rep never seen
        self.assertFalse(self.ok([rep(), rep(by="eyes")]))
        self.assertFalse(self.ok([rep(), rep(by="hit", saw=False)]))           # saw_by against saw
        self.assertFalse(self.ok([rep(), rep("lost", 0, None, saw=True)]))

    def test_the_self_test_runs_it(self) -> None:
        self.assertIn(H.SEEN, [n for n, _ in strafeseed.test_checks([])])


class ScoreTest(unittest.TestCase):
    def test_saw_by_hit(self) -> None:
        self.assertEqual(H.score([]), {"saw_by_hit": 0})
        rs = [rep(t=1), rep("timeout_alive", 32, "hit", t=2), rep("won", 90, "hit", t=3), {"event": "complete", "t": 9}]
        self.assertEqual(strafeseed.score(rs)["saw_by_hit"], 2)


class PluginTest(unittest.TestCase):
    def test_the_plugin_marks_a_hit_seen(self) -> None:
        hit = (PLUGIN / "StrafeDrill.Hit.cs").read_text()
        for s in ("_hitSeen |= _seenAt == null;", "_seenAt ??= _shownAt ?? Server.CurrentTime;",
                  '_seenAt == null && _dmgDealt == 0 ? "timeout_unseen" : "timeout_alive"', '["saw_by"]',
                  *(f'"{b}"' for b in H.SAW_BY)):
            self.assertIn(s, hit)
        main = (PLUGIN / "StrafeDrill.cs").read_text()
        self.assertLess(main.index("_dmgDealt += e.DmgHealth;"), main.index("HitSeen();"))
        judge = (PLUGIN / "StrafeDrill.Judge.cs").read_text()
        for s in ('if (result == "timeout") result = Timeout();', ".Concat(HitRow())", "ResetHit();",
                  "(_seenAt ?? _shownAt) is { } w"):
            self.assertIn(s, judge)
        self.assertLess(judge.index("result = Timeout();"), judge.index("result = Blocked(result);"))


if __name__ == "__main__":
    unittest.main()
