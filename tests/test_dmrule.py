"""coach.dmrule.pick: past the tap stage, the DM rule is re-picked from his DM sessions too."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from coach import dmdrill, dmrule, history

MATCHES = [{"moving_first_shots_pct": 43.8, "hs_pct": 59.4}]


def dm(moving: float | None, kills: int | None = 30, hs: int = 18, drill: str = "dm", verified: bool = True,
       score: float | None = 30.0, rule: str = "tap") -> dict:
    """A DM session's history line: under "tap" the moving check, under "hs" judge's moving_pct."""
    rules: dict = {"rule": rule, "checks": [{"what": "your guns (% of kills)", "ok": True}]}
    if rule == "tap":
        ok = None if moving is None else moving <= dmdrill.MOVING_MAX
        rules["checks"].append({"what": dmrule.MOVING_CHECK, "value": moving, "ok": ok})
    else:
        rules["moving_pct"] = moving
    return {"drill": drill, "evidence": {"verified": verified, "score": score, "kills": kills, "hs": hs, "rules": rules}}


PASSED = [dm(26.2), dm(12.0), dm(10.0), dm(14.0)]  # 3 kept in a row: past the tap stage


class PickTest(unittest.TestCase):
    def test_matches_alone_before_the_tap_stage(self) -> None:
        past = [dm(26.2, hs=22, kills=34), dm(10.0), dm(12.0)]  # 2 kept in a row: not yet
        self.assertEqual(dmrule.pick(MATCHES, past), dmrule.rule(MATCHES))
        self.assertEqual(dmrule.pick(MATCHES, past)[0], "tap")

    def test_his_dm_sessions_once_he_passed_tap(self) -> None:
        r, why = dmrule.pick(MATCHES, PASSED)  # his headshots (60 %) are kept too: tap stays, by its smaller gap
        self.assertEqual(r, "tap")
        self.assertEqual((why["moving_first_shots_pct"], why["hs_pct"], why["gap_tap"], why["gap_hs"]), (12.0, 60.0, -0.2, -0.5))
        self.assertEqual(why["dm"], {"moving_first_shots_pct": 12.0, "moving_first_shots_sessions": 3,
                                     "hs_pct": 60.0, "hs_sessions": 3})
        self.assertEqual(why["matches"], {"moving_first_shots_pct": 43.8, "hs_pct": 59.4})
        # his headshots fall in DM while his matches still say 59 %: the rule switches on its own
        r, why = dmrule.pick(MATCHES, [*PASSED, dm(12.0, hs=9), dm(11.0, hs=6)])
        self.assertEqual((r, why["hs_pct"], why["moving_first_shots_pct"]), ("hs", 36.7, 12.3))

    def test_under_hs_his_moving_first_shots_still_count(self) -> None:
        past = [*PASSED, *(dm(m, hs=9, rule="hs") for m in (30.0, 35.0, 40.0))]
        r, why = dmrule.pick(MATCHES, past)  # moving back to 35 %: back to tap
        self.assertEqual((r, why["moving_first_shots_pct"], why["hs_pct"]), ("tap", 35.0, 30.0))
        self.assertTrue(dmrule.counter_hard(past))  # the stage, once passed, stays passed

    def test_only_verified_scored_dm_sessions(self) -> None:
        skipped = [dm(50.0, hs=0, drill="strafe"), dm(50.0, hs=0, verified=False), dm(50.0, hs=0, score=None),
                   {"drill": "dm"}, dm(None, kills=0, rule="hs"), dm(None, kills=None, rule="hs")]
        _, why = dmrule.pick([], [*PASSED, *skipped])
        self.assertEqual(why["dm"], {"moving_first_shots_pct": 12.0, "moving_first_shots_sessions": 3,
                                     "hs_pct": 60.0, "hs_sessions": 3})
        self.assertEqual(why["matches"], {"moving_first_shots_pct": None, "hs_pct": None})

    def test_matches_fill_in_what_dm_never_measured(self) -> None:
        past = [dict(x, evidence=dict(x["evidence"], kills=0)) for x in PASSED]  # no kills: no DM headshot %
        r, why = dmrule.pick([{"hs_pct": 20.0}], past)
        self.assertEqual((r, why["hs_pct"], why["dm"]["hs_sessions"]), ("hs", 20.0, 0))

    def test_session_reads_moving_from_either_place(self) -> None:
        self.assertEqual(dmrule.session({"kills": 4, "hs": None, "rules": {"moving_pct": 5.0}}),
                         {"moving_first_shots_pct": 5.0, "hs_pct": 0.0})
        self.assertEqual(dmrule.session({}), {"moving_first_shots_pct": None, "hs_pct": None})


class SetupTest(unittest.TestCase):
    def test_setup_and_write_read_his_history(self) -> None:
        self.assertEqual(dmdrill.setup(MATCHES, PASSED)["why"]["dm"]["moving_first_shots_sessions"], 3)
        history.HISTORY.write_text("".join(json.dumps(x) + "\n" for x in PASSED))  # conftest: a temp file
        with tempfile.TemporaryDirectory() as tmp:
            dmdrill.write(MATCHES, Path(tmp))
            self.assertIn("dm", dmdrill.load(Path(tmp))["why"])
            self.assertNotIn("dm", dmdrill.load(Path(tmp) / "none")["why"])  # the default: no history read


    def test_tap_stage_needs_three_kept_sessions_in_a_row(self) -> None:
        def dm_(ok: bool | None, drill: str = "dm", verified: bool = True) -> dict:
            return {"drill": drill, "evidence": {"verified": verified, "rules": {"checks": [
                {"what": "your guns (% of kills)", "ok": True}, {"what": dmrule.MOVING_CHECK, "ok": ok}]}}}
        stage1 = [dm_(True), dm_(True), dm_(False), dm_(True), dm_(None), dm_(True), dm_(True, "strafe"),
                  dm_(True, verified=False), {"drill": "dm"}]
        self.assertFalse(dmrule.counter_hard(stage1))  # 2 in a row; unmeasured, other drills, unverified: skipped
        self.assertTrue(dmrule.counter_hard([*stage1, dm_(True), dm_(False)]))  # 3 in a row once: passed for good


if __name__ == "__main__":
    unittest.main()
