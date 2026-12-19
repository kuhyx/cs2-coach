"""Every server drill boots after a crash today: the opts coach.history.resume returns (start_spot, spray's
carry) go into its session() (coach.practice -> peekserver.boot -> serverdrills.write_session), and a
session() without that argument raised TypeError at boot, so no session of that drill could start again
that day on that map (peeks fixed in ae29201; strafe, util, timings, flow, trade and the lineups drills
here). A new drill in serverdrills.DRILLS must name them too, not take them through **opts."""
from __future__ import annotations

import inspect
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from coach import history, nadefresh, serverdrills, strafeflow, strafeseed, timingsdrill, tradedrill, utildrill

MAP = "de_dust2"
TODAY = date.today().isoformat()
ROWS = [{"spot": 1, "result": "spray", "bullets": 30, "hits_of_10": 4}, {"spot": 2, "result": "spray", "bullets": 30, "hits_of_10": 5}]


class EveryDrillTest(unittest.TestCase):
    def test_every_drill_names_what_resume_gives_it(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            h = Path(tmp) / "history.jsonl"
            for drill, sd in serverdrills.DRILLS.items():
                h.write_text(json.dumps({"drill": drill, "date": TODAY, "map": MAP, "why": "crashed", "rows": ROWS}) + "\n")
                opts = history.resume(drill, MAP, TODAY, h)
                self.assertTrue(opts, drill)  # a crash with spots resumes: start_spot, spray its carry
                params = inspect.signature(sd.session).parameters
                for key in opts | ({"more_maps": True} if sd.refill else {}):
                    self.assertIn(key, params, f"{drill}: its session() takes no {key}")
                    self.assertNotEqual(params[key].kind, inspect.Parameter.VAR_KEYWORD, drill)
                inspect.signature(sd.session).bind(MAP, **opts)


class ResumedTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())

    def test_trade_starts_at_the_crashed_spot(self) -> None:
        tradedrill.spot_file(MAP, self.tmp).write_text(json.dumps([{"me": {"weapon": "weapon_ak47"}}] * 3))
        self.assertNotIn("start_spot", tradedrill.session(MAP, folder=self.tmp))
        self.assertEqual(tradedrill.session(MAP, folder=self.tmp, start_spot=3)["start_spot"], 3)

    def test_the_others_ignore_it(self) -> None:
        utildrill.spot_file(MAP, self.tmp).write_text("[]")
        timingsdrill.spot_file(MAP, self.tmp).write_text("[]")
        for f, kw in ((strafeseed.session, {"folder": self.tmp, "w_block": False}),
                      (utildrill.session, {"folder": self.tmp, "past": []}),
                      (timingsdrill.session, {"folder": self.tmp}),
                      (strafeflow.session, {"level": 1, "bests": []})):
            self.assertEqual(f(MAP, **kw, start_spot=3), f(MAP, **kw), f)

    def test_lineups_drop_it_before_nadedrill(self) -> None:
        with mock.patch.object(nadefresh, "stale", return_value=False), \
                mock.patch.object(nadefresh.nadespare, "extra", return_value={}), \
                mock.patch.object(nadefresh.nadedrill, "session", return_value={"spots": []}) as s:
            self.assertEqual(nadefresh.of("smokes")(MAP, start_spot=3, tries=5), {"spots": []})
            nadefresh.session(MAP, start_spot=2)
        self.assertEqual([c.kwargs for c in s.call_args_list], [{"only": ("smokegrenade",), "tries": 5}, {}])


if __name__ == "__main__":
    unittest.main()
