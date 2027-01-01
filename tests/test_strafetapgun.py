"""coach.strafetapgun: the tap reps' rifle from his Deathmatch maps (idea 1798833806-4)."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import strafeseed, strafetapgun as G

M4, AK = "weapon_m4a1_silencer", "weapon_ak47"


def m(gun: str | None, moving: float | None, kept: bool | None = False, mins: float = 10.0) -> dict:
    return {"gun": gun, "moving_pct": moving, "kept": kept, "min": mins}


def dm(started: int, *maps: dict, **kw: object) -> dict:
    return {"drill": "dm", "started": started, "evidence": {"rules": {"maps": list(maps)}}, **kw}


class PickTest(unittest.TestCase):
    def pick(self, *rows: dict) -> dict | None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "history.jsonl"
            p.write_text("".join(json.dumps(r) + "\n" for r in rows))
            return G.pick(p)

    def three(self, gun: str, *moving: float) -> list[dict]:
        return [m(gun, x) for x in moving]

    def test_the_rifle_that_moves_most(self) -> None:
        got = self.pick(dm(2, *self.three(M4, 31, 34, 31)), dm(1, *self.three(M4, 90), *self.three(AK, 36, 14, 14)))
        self.assertEqual(got, {"weapon": M4, "limit": 76.5})  # the 90 is older than the last 3
        self.assertEqual(self.pick(dm(1, *self.three(AK, 40, 40, 40), *self.three(M4, 35, 35, 35)))["weapon"], AK)

    def test_keeps_the_spots_gun(self) -> None:
        ak = self.three(AK, 20, 20, 20)
        self.assertIsNone(self.pick())
        self.assertIsNone(self.pick(dm(1, *ak, *self.three(M4, 24.9, 24.9, 24.9))))  # under the lead
        self.assertIsNone(self.pick(dm(1, *ak, *self.three(M4, 40, 40))))  # too few maps
        self.assertIsNone(self.pick(dm(1, *self.three(M4, 40, 40, 40))))  # nothing to lead
        self.assertIsNone(self.pick(dm(1, *ak, m(M4, 40, None), m(M4, 40, mins=0.5), m(M4, None), m(None, 40),
                                       m("weapon_glock", 99)), dm(2, *self.three(M4, 40, 40, 40), test=True)))

    def test_session(self) -> None:
        with mock.patch.object(G, "pick", return_value=G.gun(M4)):
            with tempfile.TemporaryDirectory() as tmp:
                other = strafeseed.session("de_dust2", Path(tmp), w_block=False)
                self.assertNotIn("tap_gun", other)  # not the real drill
                given = strafeseed.session("de_dust2", Path(tmp), w_block=False, tap_gun=G.gun(AK))
                self.assertEqual(given["tap_gun"], {"weapon": AK, "limit": 73.1})
            with mock.patch.multiple(strafeseed, seeds=mock.Mock(return_value=[])), \
                    mock.patch.object(strafeseed.strafepeek, "spots", return_value=[]), \
                    mock.patch.object(strafeseed.strafegoal, "target", return_value=0), \
                    mock.patch.object(strafeseed.strafelevel, "start", return_value=0), \
                    mock.patch.object(strafeseed.strafedrill, "spot_file", return_value=Path("/nonexistent")):
                self.assertEqual(strafeseed.session("de_dust2", w_block=False)["tap_gun"]["weapon"], M4)

    def test_check(self) -> None:
        rep = {"kind": "tap", "result": "shot", "weapon": M4, "limit": 76.5}
        self.assertEqual(G.checks([rep, {"kind": "ad"}]), [(G.CHECK, True)])
        for bad in ([], [rep | {"weapon": AK}], [rep | {"limit": 73.1}]):
            self.assertEqual(G.checks(bad), [(G.CHECK, False)])
