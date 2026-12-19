"""The xhair drill's decoy bot (idea 1797709033595-0): coach.xhairdecoy, coach.xhairside, the score's
per-side win rate and the self-test's staged angle spots."""
from __future__ import annotations

import json
import math
import tempfile
import unittest
from pathlib import Path

from coach import xhairdecoy as xd
from coach import xhairreplay as xr
from coach import xhairside, xhairscore
from tests.test_xhair_flicktest import spot
from tests.test_xhairreplay import duel


def angle(deg: float = 42.0, yaw: float = 90.0) -> dict:
    """Me at the origin; the killer 1000 u ahead along +x; he looked along `yaw` at contact."""
    s = spot() | {"match_deg": deg}
    s["me_frames"] = [[0.0, 0.0, 0.0, 0.0, 0.0, 0.0], [1.5, 0.0, 0.0, 0.0, yaw, 0.0]]
    s["killer"] = {"weapon": "weapon_p90", "health": 100, "pos": [1000.0, 0.0, 0.0], "ang": [0.0, 180.0]}
    return s


class DecoyTest(unittest.TestCase):
    def test_along_his_match_yaw_at_the_killers_range_facing_him(self) -> None:
        d = xd.decoy(angle(yaw=90.0))
        self.assertAlmostEqual(d["pos"][0], 0.0, places=1)
        self.assertEqual(d["pos"][1:], [1000.0, 0.0])
        self.assertEqual(d["ang"], [0.0, -90.0])
        self.assertEqual((d["weapon"], d["health"]), ("weapon_p90", 100))

    def test_never_nearer_than_min_ahead(self) -> None:
        s = angle() | {"killer": {"pos": [50.0, 0.0, 0.0]}}
        self.assertAlmostEqual(math.hypot(*xd.decoy(s)["pos"][:2]), xd.MIN_AHEAD, places=0)

    def test_yaw_without_a_path_is_his_start_view(self) -> None:
        s = angle() | {"me_frames": []}
        s["me"] = s["me"] | {"ang": [0.0, 0.0]}
        self.assertEqual(xd.contact_yaw(s), 0.0)
        self.assertEqual(xd.decoy(s)["pos"], [1000.0, 0.0, 0.0])

    def test_only_angle_spots_get_one_and_once(self) -> None:
        self.assertNotIn("decoy", xd.attach(angle(deg=30.0)))
        a = xd.attach(angle(deg=30.1))
        self.assertIn("decoy", a)
        self.assertIs(xd.attach(a), a)  # a decoy already there stays

    def test_staged_copies(self) -> None:
        self.assertEqual(xd.staged([]), [])
        ss = xd.staged([xd.attach(angle()) | {"label": "A"}])
        self.assertEqual([s["label"] for s in ss], ["A (angle 1)", "A (angle 2)"])
        self.assertTrue(all(s["match_deg"] > xd.ANGLE_DEG and s["decoy"]["weapon"] == "weapon_p90" for s in ss))

    def test_spot_and_session_carry_it(self) -> None:
        s = xr.spot(duel(), "de_dust2")
        assert s is not None
        self.assertEqual("decoy" in s, s["match_deg"] > xd.ANGLE_DEG)
        with tempfile.TemporaryDirectory() as tmp:
            old = angle() | {"label": "old"}  # a file written before decoys
            xr.spot_file("de_dust2", Path(tmp)).write_text(json.dumps([old]))
            got = xr.session("de_dust2", Path(tmp), rows=[], day="d")["spots"][0]
            self.assertIn("decoy", got)


def rep(side: str | None, won: bool) -> dict:
    r = {"spot": 1, "result": "won" if won else "lost", "won": won, "shots": 1, "hits": 1, "head_hits": 1, "first_head": True}
    return r | ({"from": side} if side else {})


class SideTest(unittest.TestCase):
    def test_win_rate_per_side(self) -> None:
        out = xhairside.sides([rep("killer", True), rep("killer", False), rep("decoy", False), rep(None, True)])
        self.assertEqual(out["killer"], {"reps": 2, "won": 1, "pct": 50.0})
        self.assertEqual(out["decoy"], {"reps": 1, "won": 0, "pct": 0.0})
        self.assertIsNone(xhairside.sides([])["decoy"]["pct"])

    def test_score_reports_it(self) -> None:
        self.assertEqual(xhairscore.score([rep("decoy", True)])["from"]["decoy"]["won"], 1)

    def test_check_needs_both_sides_and_nothing_else(self) -> None:
        both = [rep("killer", True), rep("decoy", False), {"event": "complete"}]
        self.assertTrue(xhairside.checks(both)[0][1])
        for bad in ([], [rep(None, True)], [rep("killer", True)], [rep("decoy", True)],
                    [rep("killer", True), rep("decoy", True), rep("left", True)]):
            self.assertFalse(xhairside.checks(bad)[0][1], bad)
        self.assertIn(xhairside.checks([])[0][0], dict(xr.test_checks([])))


class StageTest(unittest.TestCase):
    def test_the_self_test_has_two_angle_spots(self) -> None:
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as tmp:
            f = xr.spot_file(xr.TEST_MAP, Path(src))
            f.write_text(json.dumps([spot(label="x")]))
            real = xr.spot_file
            xr.spot_file = lambda mp, folder=Path(src): f if folder == Path(src) else real(mp, folder)  # type: ignore[assignment]
            try:
                xr.test_stage(Path(tmp), 1)
            finally:
                xr.spot_file = real
            ss = json.loads(real(xr.TEST_MAP, Path(tmp) / "xhair").read_text())
        self.assertEqual([s["label"] for s in ss], ["x (turned)", "x", "x (angle 1)", "x (angle 2)"])
        self.assertEqual(["decoy" in s for s in ss], [False, False, True, True])
