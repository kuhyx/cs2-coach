"""Idea 1797521996-3: the spray drill counts sprays, not clicks, against a reachable min_shots."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import review, serverdrills
from coach import spraydrill as sp
from coach.paths import ROOT


def row(result: str = "spray", t: float = 100.0) -> dict:
    return {"t": t, "weapon": "weapon_famas", "result": result, "bullets": 25, "hits": 8, "tens": [7, 1, 0],
            "hits_first10": 7, "hits_of_10": 3}


def judged(rows: list[dict], need: int = 20, shots: int = 4) -> dict:
    ev = {"shots": shots, "need_shots": need, "seen_map": True, "ok_time": True, "ok_shots": shots >= need,
          "active_min": 3, "need_min": 10, "inputs": True}
    with mock.patch.object(serverdrills, "rows", return_value=rows):
        serverdrills.evidence("spray", ev, "s", [(0.0, 1000.0)], "hits_first10")
    return ev


class SprayShotsTest(unittest.TestCase):
    def test_the_drill_needs_20_sprays(self) -> None:
        self.assertEqual(sp.need(), 20)
        self.assertEqual(sp.need(ROOT / "drills" / "drills.json"), 20)
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "drills.json"
            f.write_text(json.dumps({"drills": [{"id": "dm", "min_shots": 30}]}))
            self.assertEqual(sp.need(f), 0)  # no spray drill: no need on the HUD
            out = Path(tmp)
            sp.spot_file("de_dust2", out).write_text("[]")
            self.assertEqual(sp.session("de_dust2", out)["need"], 20)

    def test_rows_with_result_spray_are_the_shots(self) -> None:
        # review 1797521996: 3 rows and a tap, 4 clicks; only whole sprays count
        rs = [row(), row("moved"), row("released"), row("blocked")]
        ev = judged(rs, shots=4)
        self.assertEqual((ev["shots"], ev["clicks"], ev["shots_of"], ev["ok_shots"], ev["verified"]),
                         (1, 4, "sprays", False, False))
        ev = judged([row() for _ in range(20)], shots=19)
        self.assertEqual((ev["shots"], ev["clicks"], ev["ok_shots"], ev["verified"]), (20, 19, True, True))

    def test_a_complete_session_sprayed_every_planned_rep(self) -> None:
        # the self-test's one lap of 2 spots, 2 sprays each: complete holds the shots too
        rs = [row(t=float(i)) for i in range(4)] + [{"t": 5.0, "event": "complete"}]
        self.assertEqual((judged(rs)["shots"], judged(rs)["ok_shots"]), (4, True))
        ev = judged(rs[:4] + [{"t": 5.0, "event": "timeup"}])
        self.assertEqual((ev["shots"], ev["ok_shots"]), (4, False))

    def test_other_drills_keep_their_clicks(self) -> None:
        ev = {"shots": 31, "need_shots": 30, "seen_map": True, "ok_time": False, "ok_shots": True}
        with mock.patch.object(serverdrills, "rows", return_value=[{"t": 1.0, "result": "won"}]):
            serverdrills.evidence("strafe", ev, "s", [(0.0, 10.0)], "won_pct")
        self.assertEqual((ev["shots"], ev["ok_shots"], ev["verified"]), (31, True, False))
        self.assertNotIn("shots_of", ev)

    def test_the_review_names_sprays(self) -> None:
        spray = {"id": "spray", "name": "Spray", "metric": "hits_first10", "target": 8, "higher": True,
                 "minutes": 10, "min_shots": 20}
        h = [{"drill": "spray", "why": "dropped", "date": "2026-12-17", "rows": [],
              "evidence": {"ok_shots": False, "shots_of": "sprays"}}] * 2
        _facts, plan = review.drill(spray, h, [])
        self.assertIn("Spray: 20 sprays is more than a session reaches", plan[0])


if __name__ == "__main__":
    unittest.main()
