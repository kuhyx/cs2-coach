"""coach.nadeplan: a lineup's stage (learn, aim, call) from the plugin's rows; a session's pick."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import nadeplan as P
from coach import serverdrills


class PlanTest(unittest.TestCase):
    def test_past_rows(self) -> None:
        """The plugin's results.jsonl: the map's rows with a label; a broken line or none at all, skipped."""
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(serverdrills, "folder", return_value=Path(tmp)):
                self.assertEqual(P.past_rows("de_mirage"), [])   # no file yet
                (Path(tmp) / "results.jsonl").write_text("\n".join([
                    json.dumps({"map": "de_mirage", "label": "a", "first": True}), "{broken",
                    json.dumps({"map": "de_dust2", "label": "b"}), json.dumps({"map": "de_mirage", "event": "complete"}),
                    json.dumps([1]), json.dumps({"map": "de_mirage", "label": "T Ramp Fash From T Ramp (stand still, left click)"})]))
                self.assertEqual(P.past_rows("de_mirage"), [{"map": "de_mirage", "label": "a", "first": True},   # an old label: its typo fixed
                                                            {"map": "de_mirage", "label": "T Ramp Flash From T Ramp (stand still, left click)"}])

    def test_stage_learn_aim_call(self) -> None:
        def r(stage, landed, first=True, shown=False):
            return {"stage": stage, "landed": landed, "first": first, "shown": shown}
        self.assertEqual(P.stage([]), ("learn", 0))
        learn = [r("learn", True), r("learn", False, False), r("learn", True, False)]
        self.assertEqual(P.stage(learn[:2]), ("learn", 1))
        self.assertEqual(P.stage(learn), ("aim", 0))
        aim = learn + [r("aim", True), r("aim", True, shown=True), r("aim", True, first=False), r("learn", True)]
        self.assertEqual(P.stage(aim), ("aim", 1))   # shown, a retry, a learn row: none counts
        call = aim + [r("aim", True)]
        self.assertEqual(P.stage(call), ("call", 0))
        self.assertEqual(P.stage(call + [r("call", True), r("aim", True), r("call", True)]), ("call", 2))
        missed = call + [r("call", True), r("call", False)]
        self.assertEqual(P.stage(missed), ("aim", 1))   # one landed aim and it is called again
        self.assertEqual(P.stage(missed + [r("aim", True)]), ("call", 0))
        self.assertEqual(P.stage([{"landed": True, "first": True}] * 2)[0], "aim")  # old rows: no stage
        void = r("learn", True) | {"learn_void": True}   # the wrong click or a moved mouse: no learned picture
        self.assertEqual(P.stage([void, void, r("learn", True)]), ("learn", 1))
        self.assertEqual(P.stage([void, r("learn", True), r("learn", True, False)]), ("aim", 0))

    def test_plan(self) -> None:
        def s(label, nade="smokegrenade", diff="medium", src="book"):
            return {"label": label, "source": src, "difficulty": diff, "side": "T", "nade": nade, "callout": label.upper()}
        def rows(label, *stages, t=1):
            return [{"label": label, "stage": st, "first": True, "landed": True, "t": t} for st in stages]
        ss = [s("new1"), s("new2", "flashbang", "easy"), s("new3", "hegrenade"), s("new4"), s("mine", src="demo"),
              s("learning"), s("aiming"), s("calling"), s("old"), s("older")]
        past = (rows("learning", "learn") + rows("aiming", "learn", "learn") + rows("calling", "learn", "learn", "aim", "aim")
                + rows("old", "learn", "learn", "aim", "aim", "call", "call", t=5)
                + rows("older", "learn", "learn", "aim", "aim", "call", "call", t=2))
        got = P.plan(ss, past)
        self.assertEqual([(x["label"], x["stage"]) for x in got],
                         [("calling", "call"), ("aiming", "aim"), ("learning", "learn"), ("new2", "learn"),
                          ("new1", "learn"), ("new4", "learn"), ("older", "call"), ("old", "call")])
        self.assertEqual(got[0]["callout"], "Smoke: CALLING")
        self.assertEqual([x["plan"] for x in got], ["going"] * 3 + ["new"] * 3 + ["review"] * 2)
        self.assertEqual(P.counts(got), {"spots": 8, "going": 3, "new": 3, "review": 2})
        self.assertEqual([x["label"] for x in P.plan(ss, past, size=4, new=3)],
                         ["calling", "aiming", "learning", "new2", "older", "old"])   # mastered: REVIEW always
        fresh = [x["label"] for x in P.plan(ss, [], size=4, new=1)]
        self.assertEqual(fresh, ["new2", "new1", "new4", "learning"])   # none under way: as many as fit
        same = [{**s("w1"), "callout": "WINDOW"}, {**s("w2"), "callout": "WINDOW"}, s("jungle")]
        self.assertEqual([x["label"] for x in P.plan(same, [], size=2)], ["w1", "jungle"])   # one a call first


class EvidenceTest(unittest.TestCase):
    def test_the_session_plan_goes_into_the_evidence(self) -> None:
        """Review 1797593309: a session served the whole 94-lineup file; its evidence says what it took."""
        from coach import history
        plan = {"spots": 12, "going": 7, "new": 3, "review": 2, "every": False}

        def ev(body: dict) -> dict:
            e = {"seen_map": True, "ok_time": True, "ok_shots": True, "verified": True}
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / "session.json").write_text(json.dumps(body))
                with mock.patch.object(serverdrills, "folder", return_value=Path(tmp)), \
                        mock.patch.object(serverdrills, "rows", return_value=[{"t": 1, "landed": True, "first": True}]):
                    serverdrills.evidence("nades", e, "s", [(0.0, 5.0)], "landed_of_5")
            return e
        self.assertEqual(ev({"id": "s", "plan": plan})["plan"], plan)
        self.assertNotIn("plan", ev({"id": "other", "plan": plan}))   # another session's file
        self.assertNotIn("plan", ev({"id": "s"}))
        self.assertIn("plan", history.KEEP)
