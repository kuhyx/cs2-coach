"""A peek session crashed today resumes at its last spot: history.resume's start_spot goes to session.json
(it raised TypeError in peekreplay.session), and the pick is the crashed one's (peekpool.past skips crashes)."""
from __future__ import annotations

import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from coach import history, peekreplay, serverdrills

SPOTS = [{"label": f"S{i}", "me": {"weapon": "weapon_ak47"}} for i in range(15)]
CLEAN = [{"label": "S0", "result": "won", "counted": True}] * 2


class ResumeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.h = self.tmp / "history.jsonl"
        p = mock.patch.object(history, "HISTORY", self.h)
        p.start()
        self.addCleanup(p.stop)
        peekreplay.replay_file("de_dust2", self.tmp).write_text(json.dumps(SPOTS))
        today = date.today()
        self.today = today.isoformat()
        self.log([{"drill": "peeks", "date": (today - timedelta(days=d)).isoformat(), "map": "de_dust2", "rows": CLEAN}
                  for d in (2, 1)])

    def log(self, recs: list[dict]) -> None:
        with self.h.open("a") as f:
            f.writelines(json.dumps(r) + "\n" for r in recs)

    def body(self, sid: str, **opts: object) -> dict:
        f = serverdrills.write_session("peeks", "de_dust2", sid, 10, dest=self.tmp / sid, folder=self.tmp, **opts)
        return json.loads(f.read_text())

    def test_a_crash_resumes_at_its_last_spot_with_the_same_spots(self) -> None:
        first = self.body("s1")
        self.assertNotIn("start_spot", first)
        self.log([{"drill": "peeks", "date": self.today, "map": "de_dust2", "why": "crashed",
                   "rows": [{"spot": 1, "label": "S1", "result": "lost"}, {"spot": 3, "label": "S3", "result": "won"}]}])
        opts = history.resume("peeks", "de_dust2", self.today)
        self.assertEqual(opts, {"start_spot": 3})
        again = self.body("s2", **opts)
        self.assertEqual(again["start_spot"], 3)
        self.assertEqual([s["label"] for s in again["spots"]], [s["label"] for s in first["spots"]])
        self.assertEqual(again["plan"], first["plan"])
        self.assertEqual(history.resume("peeks", "de_mirage", self.today), {})  # another map: from the first


if __name__ == "__main__":
    unittest.main()
