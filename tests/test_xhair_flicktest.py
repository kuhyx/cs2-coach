"""coach.xhairreplay's self-test flick spot: a rifle spot turned away from the head, played first,
and the e2e check that a flick from over 30 degrees off gets the longer grace."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import xhairreplay as xr
from tests.test_xhairreplay import duel

NAME = "a flick from over 30 degrees off gets the longer grace (the turned spot)"


def spot(weapon: str = "weapon_m4a1_silencer", yaw: float = 0.0, label: str = "A") -> dict:
    """Me at the origin, the killer's head straight ahead along +x at eye level."""
    return {"label": label, "match_deg": 1.0, "me": {"weapon": weapon, "pos": [0.0, 0.0, 0.0], "ang": [0.0, yaw]},
            "killer": {"pos": [1000.0, 0.0, 0.0]}, "me_frames": [[0.0, 0.0, 0.0, 0.0, yaw, 0.0], [0.1, 1.0, 0.0, 0.0, 150.0, 2.0]]}


class TurnedTest(unittest.TestCase):
    def test_start_off(self) -> None:
        self.assertEqual(xr.start_off(spot()), 0.0)
        self.assertEqual(xr.start_off(spot(yaw=20.0)), 20.0)

    def test_the_rifle_spot_nearest_the_head_turned(self) -> None:
        ss = [spot(yaw=10.0, label="far"), spot("weapon_p250", label="pistol"), spot(yaw=2.0, label="near")]
        t = xr.turned(ss)
        assert t is not None
        self.assertEqual(t["label"], "near (turned)")
        self.assertEqual(t["me"]["ang"], [0.0, 62.0])
        self.assertEqual(t["me"]["weapon"], "weapon_m4a1_silencer")
        self.assertEqual(t["me_frames"], [[0.0, 0.0, 0.0, 0.0, 62.0, 0.0], [0.1, 1.0, 0.0, 0.0, -150.0, 2.0]])  # wrapped
        self.assertEqual(xr.start_off(t), 62.0)
        self.assertEqual(ss[2]["me"]["ang"], [0.0, 2.0])  # the spot itself is untouched

    def test_no_rifle_no_turned_spot(self) -> None:
        self.assertIsNone(xr.turned([spot("weapon_p250")]))
        self.assertIsNone(xr.turned([]))


class StageTest(unittest.TestCase):
    def stage(self, ss: list[dict]) -> tuple[dict, list[dict]]:
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as tmp:
            f = xr.spot_file(xr.TEST_MAP, Path(src))
            f.write_text(json.dumps(ss))
            with mock.patch.object(xr, "spot_file", lambda mp, folder=Path(src): f if folder == Path(src) else folder / f.name):
                opts = xr.test_stage(Path(tmp), 1)
            return opts, json.loads((opts["folder"] / f.name).read_text())

    def test_turned_spot_staged_first_and_played_first(self) -> None:
        opts, staged = self.stage([spot(yaw=5.0, label="x")])
        self.assertEqual(opts["start_spot"], 1)
        self.assertEqual([s["label"] for s in staged], ["x (turned)", "x", "x (angle 1)", "x (angle 2)"])

    def test_without_a_rifle_no_turned_spot(self) -> None:
        opts, staged = self.stage([spot("weapon_p250", label="p")])
        self.assertEqual(opts["start_spot"], 0)
        self.assertEqual([s["label"] for s in staged], ["p", "p (angle 1)", "p (angle 2)"])

    def test_from_a_real_duel(self) -> None:
        s = xr.spot(duel(), "de_dust2")
        assert s is not None
        t = xr.turned([s])
        assert t is not None
        self.assertEqual({k for k in s if s[k] != t[k]}, {"label", "me", "me_frames"})
        self.assertEqual({k for k in s["me"] if s["me"][k] != t["me"][k]}, {"ang"})
        self.assertEqual([f[4] - g[4] for f, g in zip(t["me_frames"], s["me_frames"])], [xr.TURN] * len(s["me_frames"]))


class CheckTest(unittest.TestCase):
    def test_flick_with_the_longer_grace(self) -> None:
        good = {"kind": "flick", "seen_t": 0.0, "start_off": 60.4, "grace": 0.75}
        self.assertTrue(dict(xr.test_checks([good, {"kind": "height", "seen_t": 0.4}]))[NAME])
        for bad in ({**good, "grace": 0.5}, {**good, "start_off": 12.0}, {**good, "start_off": None},
                    {**good, "kind": "height"}, {"event": "complete"}):
            self.assertFalse(dict(xr.test_checks([bad]))[NAME], bad)


if __name__ == "__main__":
    unittest.main()
