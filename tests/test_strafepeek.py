"""coach.strafepeek: his open peeks spots as strafe spots (idea 1797601701-3), the per-spot counter_pct,
and the self-test's staged peeks spot and check."""
from __future__ import annotations

import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import strafedrill, strafepeek as sp, strafeseed
from coach.peekreplay import WINS_NEEDED

MP = "de_mirage"


def spot(label: str, pos: list[float] | None = None) -> dict:
    return {"label": label, "count": 2, "me": {"weapon": "weapon_ak47", "health": 80, "armor": 87, "helmet": True,
            "pos": pos or [0.0, 0.0, 0.0], "ang": [0.0, 0.0], "nades": []},
            "killer": {"weapon": "weapon_p90", "health": 100, "armor": 100, "helmet": True},
            "react_s": 0.265, "frames": 3, "other": []}


def rows(label: str, n: int, counted: bool, sight: list[float] | None = None) -> list[dict]:
    return [{"label": label, "result": "won", "counted": counted, "sight_at": sight} for _ in range(n)]


class Spots(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / f"replay_{MP}.json").write_text(json.dumps([spot("B vs Catwalk"), spot("A vs Jungle"), spot("No sight")]))

    def sessions(self) -> list[dict]:
        return [{"date": "2026-12-18", "map": MP, "rows": rows("B vs Catwalk", 3, False, [100, 0, 0])
                 + rows("B vs Catwalk", 1, False, [300, 0, 10]) + rows("A vs Jungle", 2, True, [50, 50, 0])
                 + rows("No sight", 2, False)},
                {"date": "2026-12-19", "map": "de_dust2", "rows": rows("Elsewhere", 2, False, [1, 1, 1])}]

    def test_open_spots_only(self) -> None:
        out = sp.spots(MP, self.sessions(), "2026-12-20", self.tmp)
        self.assertEqual([s["label"] for s in out], ["Peeks: B vs Catwalk"])  # A cleared, one without a sight
        s = out[0]
        self.assertEqual((s["peek"], s["counter_only"], s["map"]), ("B vs Catwalk", True, MP))
        self.assertEqual(s["killer"]["pos"], [100, 0, 0])  # the median of 100, 100, 100, 300
        self.assertEqual(s["me"]["pos"], [0.0, 0.0, 0.0])
        self.assertEqual((s["dist"], s["me"]["ang"][1], s["killer"]["ang"][1]), (100, 0.0, 180.0))
        self.assertNotIn("nades", s["me"])
        self.assertEqual((s["killer"]["weapon"], s["limit"], s["react_s"], s["killer_frames"]),
                         ("weapon_p90", strafedrill.limit("weapon_ak47"), 0.265, []))
        self.assertAlmostEqual(math.dist(s["me"]["pos"], s["killer"]["pos"]), 100)

    def test_last_session_decides(self) -> None:
        ss = self.sessions()
        ss.append({"date": "2026-12-19", "map": MP, "rows": rows("B vs Catwalk", WINS_NEEDED, True)})
        self.assertEqual(sp.spots(MP, ss, "2026-12-20", self.tmp), [])  # cleared in the last session that played it
        ss.append({"date": "2026-12-19", "map": MP, "rows": rows("B vs Catwalk", WINS_NEEDED, False)})
        self.assertEqual([s["peek"] for s in sp.spots(MP, ss, "2026-12-20", self.tmp)], ["B vs Catwalk"])  # open again

    def test_at_most_max_spots(self) -> None:
        labels = [f"S{i}" for i in range(sp.MAX_SPOTS + 2)]
        (self.tmp / f"replay_{MP}.json").write_text(json.dumps([spot(x) for x in labels]))
        ss = [{"date": "2026-12-18", "map": MP, "rows": [r for x in labels for r in rows(x, 1, False, [5, 5, 5])]}]
        self.assertEqual([s["peek"] for s in sp.spots(MP, ss, "2026-12-20", self.tmp)], labels[:sp.MAX_SPOTS])

    def test_the_bot_stands_where_one_stood(self) -> None:
        pts = [[0, 100, 0], [100, 0, 0], [90, 90, 10], [100, 100, 0], [0, 0, 0]]
        self.assertEqual(sp.near_median(pts), [90, 90, 10])  # the median per axis, 90,90,0, is nobody's place
        self.assertEqual(sp.near_median([[0, 0, 0], [0, 10, 0]]), [0, 0, 0])  # as near: the first
        ss = [{"date": "2026-12-18", "map": MP, "rows": [r for p in pts for r in rows("B vs Catwalk", 1, False, p)]}]
        self.assertEqual(sp.spots(MP, ss, "2026-12-20", self.tmp)[0]["killer"]["pos"], [90, 90, 10])

    def test_a_blocked_spot_stays_away_and_the_next_takes_its_slot(self) -> None:
        labels = [f"S{i}" for i in range(sp.MAX_SPOTS + 1)]
        (self.tmp / f"replay_{MP}.json").write_text(json.dumps([spot(x) for x in labels]))
        ss = [{"date": "2026-12-18", "map": MP, "rows": [r for x in labels for r in rows(x, 1, False, [500, 5, 5])]}]
        drop = {"event": "spot_unseen", "map": MP, "peek": "S1", "me": [0, 0, 0], "killer": [500, 5, 5]}
        past = [{"drill": "strafe", "map": MP, "rows": [{"result": "blocked"}, drop]}]
        left = ["S0", "S2", "S3", "S4"]
        self.assertEqual([s["peek"] for s in sp.spots(MP, ss, "2026-12-20", self.tmp, past)], left)
        with mock.patch("coach.history.load", return_value=past):  # his history is the default
            self.assertEqual([s["peek"] for s in sp.spots(MP, ss, "2026-12-20", self.tmp)], left)
        ss[0]["rows"] += rows("S1", 2, False, [500, 90, 5])  # new sights: its place moved
        self.assertEqual([s["peek"] for s in sp.spots(MP, ss, "2026-12-20", self.tmp, past)], labels[:sp.MAX_SPOTS])

    def test_no_file_no_spots(self) -> None:
        self.assertEqual(sp.spots("de_nuke", [], None, self.tmp), [])

    def test_history_is_the_default(self) -> None:
        with mock.patch("coach.peekpool.past", return_value=self.sessions()):
            self.assertEqual(len(sp.spots(MP, folder=self.tmp)), 1)

    def test_no_pool_spot_without_pos_or_recheck(self) -> None:
        s = spot("B vs Catwalk")
        s["me"].pop("pos")
        self.assertIsNone(sp.spot(s, MP, [1.0, 2.0, 3.0]))
        (self.tmp / f"replay_{MP}.json").write_text(json.dumps([s]))
        self.assertEqual(sp.spots(MP, self.sessions(), "2026-12-20", self.tmp), [])
        bare = {"label": "x", "me": {"pos": [0, 0, 0]}}
        out = sp.spot(bare, MP, [10, 0, 0])
        self.assertEqual((out["me"]["weapon"], out["killer"]["weapon"], out["react_s"]), ("weapon_ak47", "weapon_ak47", 0.3))

    def test_recheck_spot_is_not_open(self) -> None:
        pool = [spot("B vs Catwalk") | {"recheck": True}]
        with mock.patch("coach.peekpool.pick", return_value=(pool, {})):
            self.assertEqual(sp.spots(MP, self.sessions(), "2026-12-20", self.tmp), [])

    def test_sights_ignore_bad_rows(self) -> None:
        rs = [{"label": "a", "sight_at": [1, 2]}, {"label": "a", "sight_at": ["x", 1, 2]}, {"label": "a"},
              {"label": "b", "sight_at": [1, 2, 3]}, {"label": "a", "sight_at": [1, 2, 3]}]
        self.assertEqual(sp.sights(rs, "a"), [[1, 2, 3]])


class Score(unittest.TestCase):
    def test_counter_pct_per_spot(self) -> None:
        reps = [{"peek": "A", "stop": "counter", "moving": False}, {"peek": "A", "stop": "release", "moving": False},
                {"peek": "A", "stop": "moving", "moving": True}, {"peek": "A", "stop": "counter", "moving": True},
                {"peek": "B", "stop": "release", "moving": False}, {"peek": "B", "result": "parked", "stop": "still"},
                {"peek": "C", "result": "timeout_unseen"}, {"stop": "counter", "moving": False}]
        self.assertEqual(sp.score(reps), {"peek_counter": {"A": {"reps": 4, "counter_pct": 25.0},
                                                              "B": {"reps": 2, "counter_pct": 0.0}}})

    def test_seed_score_adds_peek_counter_inside_the_windows(self) -> None:
        rs = [{"t": 10, "result": "won", "peek": "A", "stop": "counter", "moving": False},
              {"t": 500, "result": "won", "peek": "A", "stop": "release", "moving": False},
              {"event": "complete"}]
        out = strafeseed.score(rs, [(0, 20)])
        self.assertEqual(out["peek_counter"], {"A": {"reps": 1, "counter_pct": 100.0}})
        self.assertEqual(out["reps"], 1)
        self.assertEqual(strafeseed.score(rs)["peek_counter"]["A"]["reps"], 2)


class SelfTest(unittest.TestCase):
    def test_stage(self) -> None:
        near = {"label": "A", "dist": 100, "killer": {"pos": [1, 2, 3]}}
        far = {"label": "B", "dist": 500, "killer": {"pos": [4, 5, 6]}}
        got = sp.stage([near, far])
        self.assertEqual((got["label"], got["peek"], got["counter_only"], got["killer"]), ("Peeks: (test, B)", "B", True, far["killer"]))

    def test_checks(self) -> None:
        good = [{"peek": "A", "counter_only": True, "stop": "counter", "moving": False, "won": True},
                {"peek": "A", "counter_only": True, "stop": "release", "moving": False, "won": False}]
        self.assertTrue(sp.checks(good)[0][1])
        self.assertFalse(sp.checks([])[0][1])
        self.assertFalse(sp.checks([good[0] | {"counter_only": False}])[0][1])
        self.assertFalse(sp.checks([good[1] | {"won": True}])[0][1])
        self.assertTrue(sp.checks([good[0] | {"tap_ms": 150}])[0][1])
        self.assertFalse(sp.checks([good[0] | {"tap_ms": 254}])[0][1])  # review 1797861631 row 90: "COUNTER 254 ms"
        self.assertIn(sp.checks([])[0], strafeseed.test_checks([]))


class Session(unittest.TestCase):
    def test_real_session_gets_peek_spots(self) -> None:
        with mock.patch("coach.strafepeek.spots", return_value=[{"label": "Peeks: x"}]) as m, \
                mock.patch.object(strafeseed, "seeds", return_value=[]), \
                mock.patch.object(strafedrill, "spot_file", return_value=Path("/nonexistent")):
            self.assertEqual(strafeseed.session(MP)["spots"], [{"label": "Peeks: x"}])
            m.assert_called_once_with(MP)
            self.assertEqual(strafeseed.session(MP, folder=Path("/tmp/x"))["spots"], [])


if __name__ == "__main__":
    unittest.main()
