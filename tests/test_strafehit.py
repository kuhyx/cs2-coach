"""coach.strafehit: a bot he hit was not unseen (review 1797862536), the clock starts by a trace (review 1798650060)."""
from __future__ import annotations

import unittest

from coach import strafehit as H, strafeseed
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "StrafeDrill"


def rep(result: str = "won", dmg: object = 100, by: object = "spotted", **kw: object) -> dict:
    return {"spot": 1, "result": result, "dmg_dealt": dmg, "saw_by": by, "saw": by is not None, **kw}


TRACED = rep(by="trace", seen_off_deg=7.7)


class ChecksTest(unittest.TestCase):
    def ok(self, reps: list[dict]) -> bool:
        [(name, good)] = H.checks(reps)
        self.assertEqual(name, H.SEEN)
        return good

    def test_hit_reps_are_seen(self) -> None:
        self.assertTrue(self.ok([TRACED, rep("timeout_alive", 32, "hit"), rep("blocked", 0, None)]))
        self.assertTrue(self.ok([TRACED, rep("timeout_unseen", 0, None), rep("lost", 0, "spotted")]))

    def test_what_fails(self) -> None:
        self.assertFalse(self.ok([]))
        self.assertFalse(self.ok([TRACED | {"dmg_dealt": 0}]))             # no rep hit the bot
        self.assertFalse(self.ok([rep(dmg=True, by="trace", seen_off_deg=7.7)]))
        self.assertFalse(self.ok([TRACED, rep("timeout_unseen", 32, "hit")]))    # a hit rep logged unseen
        self.assertFalse(self.ok([TRACED, rep("blocked", 32, "hit")]))
        self.assertFalse(self.ok([TRACED, rep("timeout_alive", 32, None)]))      # a hit rep never seen
        self.assertFalse(self.ok([TRACED, rep(by="eyes")]))
        self.assertFalse(self.ok([TRACED, rep(by="hit", saw=False)]))           # saw_by against saw
        self.assertFalse(self.ok([TRACED, rep("lost", 0, None, saw=True)]))

    def test_a_trace_started_the_clock(self) -> None:
        self.assertTrue(self.ok([TRACED, rep()]))
        for bad in ([rep()], [rep(by="hit")], [TRACED, rep(by="trace")], [rep(by="trace", seen_off_deg=None)]):
            self.assertFalse(self.ok(bad))

    def test_old_rows_are_still_seen(self) -> None:
        self.assertTrue(all(H.seen(r) for r in (rep(), rep(by="hit"), rep("timeout_unseen", 0, None))))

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

    def test_the_first_clear_trace_starts_the_clock(self) -> None:
        sight = (PLUGIN / "StrafeDrill.InSight.cs").read_text()
        for s in ("const float SeekS = 0.1f;", "const float ViewDeg = 40f;", "off >= (_wide == true ? WideViewDeg : ViewDeg)", "TowardSeen(me, bot);",
                  "_seenAt == null && Los.Clear(me, feet with { Z = feet.Z + Los.EyeZ })", "(_seenAt, _traceSeen) = (now, true);"):
            self.assertIn(s, sight)
        blocked = (PLUGIN / "StrafeDrill.Blocked.cs").read_text()
        self.assertIn("_seenAt == null ? SeekS : LookS", blocked)
        self.assertLess(blocked.index("if (clear) _clearLooks++;"), blocked.index("InSight(me, bot, b, clear, at, began);"))
        self.assertIn("ResetInSight();", (PLUGIN / "StrafeDrill.Hit.cs").read_text())
        main = (PLUGIN / "StrafeDrill.cs").read_text()   # the trace first, then Spotted: the earlier one counts
        self.assertLess(main.index("Look(me, bot, now);"), main.index("if (_seenAt == null && Game.Spotted(bot, me)) _seenAt = now;"))


if __name__ == "__main__":
    unittest.main()
