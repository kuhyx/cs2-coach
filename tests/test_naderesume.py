"""coach.naderesume and nadefresh: a crashed lineups session goes on in its plan, scored as one (review 1797683317)."""
from __future__ import annotations

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from coach import history, nadefresh, naderesume, serverdrills

MAP, DAY, SID, T = "de_dust2", "2026-12-19", "1797683310-de_dust2", 1797684085.9
SPOTS = [{"label": "A"}, {"label": "B"}]


def row(spot: int, label: str, t: float = T, **kw: object) -> dict:
    return {"session": SID, "map": MAP, "t": t, "spot": spot, "label": label, "landed": True, "first": True} | kw


class CarryTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = TemporaryDirectory()
        self.f = Path(self.tmp.name) / "nadedrill"
        naderesume.save(MAP, {"spots": SPOTS, "laps": 1}, self.f, DAY)
        (self.f / "state.json").write_text(json.dumps({"session": SID, "state": {"Current": 1}}))
        self.rows([row(1, "A"), row(2, "B", t=T - 50)])

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def rows(self, rs: list[dict]) -> None:
        (self.f / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rs) + "{\n[1]\n")

    def carry(self, now: float = T + 60, day: str = DAY) -> dict | None:
        return naderesume.carry(MAP, self.f, now, day)

    def test_the_crashed_plan_comes_back_with_its_id(self) -> None:
        self.assertEqual(self.carry(), {"spots": SPOTS, "laps": 1, "resume_of": SID})

    def test_the_crashed_record_becomes_resumed(self) -> None:
        other = {"drill": "smokes", "server": "x", "why": "crashed", "started": 1}
        rec = {"drill": "smokes", "server": SID, "why": "crashed", "started": 2}
        history.HISTORY.write_text(json.dumps(other) + "\n" + json.dumps(rec) + "\n")
        self.carry()
        self.assertEqual([r["why"] for r in history.load()], ["crashed", "resumed"])
        self.assertIn("resumed_by", history.load()[1])
        naderesume._mark(SID)   # already resumed: left as it is
        self.assertEqual([r["why"] for r in history.load()], ["crashed", "resumed"])

    def test_none(self) -> None:
        self.assertIsNone(self.carry(now=T + naderesume.RESUME_S + 1))   # over 30 minutes
        self.assertIsNone(self.carry(day="2026-12-20"))                  # another day's plan
        self.assertIsNone(naderesume.carry("de_mirage", self.f, T, DAY))  # another map's state
        self.rows([row(1, "B")])
        self.assertIsNone(self.carry())                                   # a row off the plan
        self.rows([row(3, "A")])
        self.assertIsNone(self.carry())
        self.rows([row(1, "A"), {"session": SID, "t": T, "event": "timeup"}])
        self.assertIsNone(self.carry())                                   # it ended
        self.rows([{"session": SID, "t": T, "event": "ready"}])
        self.assertIsNone(self.carry())                                   # no throw
        (self.f / "results.jsonl").unlink()
        self.assertIsNone(self.carry())
        (self.f / "state.json").write_text("[]")
        self.assertIsNone(self.carry())
        (self.f / "state.json").unlink()
        self.assertIsNone(self.carry())

    def test_before(self) -> None:
        rec = {"drill": "smokes", "server": SID, "why": "resumed", "rows": [row(1, "A"), 3],
               "evidence": {"wins": [[10, 20], [5], "x"]}}
        history.HISTORY.write_text(json.dumps({"server": "y"}) + "\n" + json.dumps(rec) + "\n")
        self.assertEqual(naderesume.before(SID), ([row(1, "A")], [(10.0, 20.0)]))
        self.assertEqual(naderesume.before("nope"), ([], []))
        history.HISTORY.write_text(json.dumps({"server": SID, "evidence": None}) + "\n")
        self.assertEqual(naderesume.before(SID), ([], []))


class FreshTest(unittest.TestCase):
    def test_a_real_session_keeps_its_plan_and_a_crash_gets_it_back(self) -> None:
        f = serverdrills.folder("nades")
        with mock.patch.object(nadefresh, "stale", return_value=False), \
                mock.patch.object(nadefresh.nadespare, "extra", return_value={}), \
                mock.patch.object(nadefresh.nadedrill, "session", return_value={"spots": SPOTS}) as s:
            self.assertEqual(nadefresh.of("smokes")(MAP), {"spots": SPOTS})
            self.assertEqual(json.loads(naderesume.plan_file(MAP, f).read_text())["body"], {"spots": SPOTS})
            with mock.patch.object(naderesume, "carry", return_value={"spots": [], "resume_of": SID}) as c:
                self.assertEqual(nadefresh.of("smokes")(MAP, start_spot=2), {"spots": [], "resume_of": SID})
                self.assertEqual(nadefresh.session(MAP, start_spot=2, every=True, folder=f), {"spots": SPOTS})
                self.assertEqual(nadefresh.session(MAP, start_spot=2, folder=f), {"spots": SPOTS})
            c.assert_called_once_with(MAP, f)
            self.assertEqual(s.call_count, 3)

    def test_a_resumed_session_scores_with_the_crashed_one(self) -> None:
        old = [row(1, "A", landed=False)]
        new = [{"event": "resumed", "of": SID, "session": "n", "t": T + 100}, row(2, "B", t=T + 200) | {"session": "n"}]
        history.HISTORY.write_text(json.dumps({"server": SID, "rows": old, "evidence": {"wins": [[T - 10, T + 10]]}}) + "\n")
        g = nadefresh.score(new, [(T + 90, T + 300)])
        self.assertEqual((g["throws"], g["tried"], g["landed"]), (2, 2, 1))
        self.assertEqual(nadefresh.score(new)["tried"], 2)
        self.assertEqual(nadefresh.score(new[1:], [(T + 90, T + 300)])["tried"], 1)   # no resume: its own rows


if __name__ == "__main__":
    unittest.main()
