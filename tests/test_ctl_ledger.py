"""coach.ledger (signed credit rows) and coach.session_math (on-map spans, kills, score).

The HMAC key and the ledger live in temp dirs: the real /etc key and
~/.local/share/cs2_guard are never read or written.
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import ledger as L
from coach import session_math as SM

A = {"date": "2026-12-15", "drill": "prefire", "started": 1765800000.7, "minutes": 15, "map": "de_mirage"}


class LedgerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.key = self.tmp / "hmac.key"
        self.key.write_bytes(b"secret\n")
        self.ledger = self.tmp / "guard" / "ledger.json"
        for name, val in (("KEY_FILE", self.key), ("LEDGER", self.ledger)):
            p = mock.patch.object(L, name, val)
            p.start()
            self.addCleanup(p.stop)

    def rows(self) -> list[dict]:
        return json.loads(self.ledger.read_text())["entries"]

    def test_first_row_then_top_ups(self) -> None:
        self.assertEqual(L.credit(A, {"active_min": 4, "shots": 100}), 4)
        self.assertEqual(L.credit(A, {"active_min": 4, "shots": 120}, already=4), 4)  # nothing new
        self.assertEqual(L.credit(A, {"active_min": 9, "shots": 300}, already=4), 9)
        first, top = self.rows()
        self.assertEqual((first["entry_id"], first["amount"]), ("drill:2026-12-15:prefire:1765800000", 1))
        self.assertEqual((top["entry_id"], top["amount"]), ("drill:2026-12-15:prefire:1765800000:9", 0))
        self.assertEqual((top["detail"]["active_min"], top["detail"]["session_min"]), (5, 9))
        self.assertEqual(first["detail"]["map"], "de_mirage")
        self.assertEqual(first["hmac"], L.signature(first, b"secret"))

    def test_add_signs_credits_and_voids_once(self) -> None:
        self.assertTrue(L.add("void:x", "void", "2026-12-15", {"drill": "match", "active_min": 3}))
        self.assertFalse(L.add("void:x", "void", "2026-12-15", {"drill": "match", "active_min": 9}))
        L.credit(A, {"active_min": 4, "shots": 1})
        rows = self.rows()
        self.assertEqual([(r["kind"], r["amount"]) for r in rows], [("void", 0), ("credit", 1)])
        self.ledger.write_text(json.dumps({"entries": [*rows, {**rows[0], "entry_id": "forged"}, {**rows[1], "detail": 1}]}))
        self.assertEqual(L.signed(), rows)
        with mock.patch.object(L, "KEY_FILE", self.tmp / "none"):
            self.assertFalse(L.add("y", "credit", "2026-12-15", {}))
            self.assertEqual(L.signed(), [])

    def test_same_row_twice_is_written_once(self) -> None:
        L.credit(A, {"active_min": 4, "shots": 1})
        L.credit(A, {"active_min": 5, "shots": 1})
        self.assertEqual(len(self.rows()), 1)

    def test_done_trusts_only_signed_rows_of_the_day(self) -> None:
        L.credit(A, {"active_min": 4, "shots": 1})
        L.credit({**A, "drill": "spray", "map": None, "mode": "deathmatch"}, {"active_min": 2, "shots": 1})
        rows = self.rows()
        self.assertEqual(rows[1]["detail"]["map"], "deathmatch")
        forged = {**rows[1], "detail": {**rows[1]["detail"], "drill": "forged"}}
        self.ledger.write_text(json.dumps({"entries": [*rows, forged, {**rows[0], "hmac": None}, "junk"]}))
        self.assertEqual(L.done("2026-12-15"), {"prefire", "spray"})
        self.assertEqual(L.done("2026-12-14"), set())
        self.assertEqual(L.done("2026-12-15", self.tmp / "missing.json"), set())

    def test_broken_ledger_reads_as_empty(self) -> None:
        for text in ("{not json", "[]", '{"other": 1}'):
            self.ledger.parent.mkdir(exist_ok=True)
            self.ledger.write_text(text)
            self.assertEqual(L._read(self.ledger), [])

    def test_no_key_nothing_signed(self) -> None:
        for key in (self.tmp / "missing.key", self.key):
            self.key.write_bytes(b"  \n")  # an empty key is no key either
            with mock.patch.object(L, "KEY_FILE", key):
                self.assertIsNone(L._key())
                self.assertIsNone(L.credit(A, {"active_min": 4, "shots": 1}))
                self.assertEqual(L.done("2026-12-15"), set())
        self.assertFalse(self.ledger.exists())


class OnTargetTest(unittest.TestCase):
    def test_modes_mode_and_map(self) -> None:
        self.assertTrue(SM.on_target({"modes": ["deathmatch", "casual"]}, {"mode": "casual"}))
        self.assertFalse(SM.on_target({"mode": "deathmatch"}, {"mode": "casual"}))
        self.assertTrue(SM.on_target({"map": "aim_botz"}, {"map": "workshop/3070244462/aim_botz"}))
        self.assertTrue(SM.on_target({"map": "x", "id": 3070244462}, {"map": "workshop/3070244462/y"}))
        self.assertFalse(SM.on_target({"map": None}, {"map": "de_dust2"}))
        self.assertFalse(SM.on_target({"map": "de_dust2"}, {}))


class WindowsTest(unittest.TestCase):
    A = {"map": "de_dust2"}

    def s(self, t: float, mp: str = "de_dust2") -> dict:
        return {"t": t, "map": mp}

    def test_merges_consecutive_samples_and_runs_to_now(self) -> None:
        samples = [self.s(0), self.s(10), self.s(20)]
        self.assertEqual(SM.windows(self.A, samples, now=25), [(0, 25)])

    def test_a_gap_breaks_the_span(self) -> None:
        samples = [self.s(0), self.s(10), self.s(100), self.s(105, "lobby")]
        self.assertEqual(SM.windows(self.A, samples, now=200), [(0, 10), (100, 105)])

    def test_a_lone_last_sample_counts_up_to_the_heartbeat(self) -> None:
        self.assertEqual(SM.windows(self.A, [self.s(0, "lobby"), self.s(50)], now=60), [(50, 60)])
        self.assertEqual(SM.windows(self.A, [self.s(50)], now=500), [(50, 50 + SM.SAMPLE_GAP)])
        self.assertEqual(SM.windows(self.A, [self.s(50)], now=50), [])
        self.assertEqual(SM.windows(self.A, [], now=50), [])

    def test_inside(self) -> None:
        self.assertTrue(SM.inside(5, [(0, 1), (4, 6)]))
        self.assertFalse(SM.inside(3, [(0, 1), (4, 6)]))


class SampleTest(unittest.TestCase):
    def test_the_gun_in_his_hands(self) -> None:
        ws = {"weapon_0": {"name": "weapon_knife", "state": "holstered"}, "weapon_1": "junk",
              "weapon_2": {"name": "weapon_ak47", "state": "active"}}
        self.assertEqual(SM.gsi_sample({"player": {"weapons": ws}})["gun"], "weapon_ak47")
        self.assertIsNone(SM.gsi_sample({"player": {"weapons": {"weapon_0": ws["weapon_0"]}}})["gun"])
        self.assertIsNone(SM.gsi_sample({})["gun"])


class KillsAndScoreTest(unittest.TestCase):
    def test_kill_and_headshot_steps(self) -> None:
        a = {"map": "de_dust2"}
        me = {"map": "de_dust2", "me": True}
        samples = [{**me, "kills": 0, "rhs": 0}, {**me, "kills": 2, "rhs": 1}, {**me, "kills": 2, "rhs": 1},
                   {"map": "lobby", "me": True, "kills": 9, "rhs": 9},       # off target: resets
                   {**me, "kills": 0, "rhs": 0}, {**me, "kills": 3, "rhs": 2},
                   {**me, "me": False, "kills": 30}, {**me, "kills": None}]
        self.assertEqual(SM.kill_counts(a, samples), (5, 3))

    def test_kills_per_10_min(self) -> None:
        d = {"score": "kills_10min"}
        self.assertEqual(SM.score(d, [], [], on_map_s=120, ev={"kills": 7}), 35.0)
        self.assertIsNone(SM.score(d, [], [], on_map_s=59, ev={"kills": 7}))

    def test_input_metric_needs_enough_first_shots(self) -> None:
        d = {"score": "input", "metric": "counter_pct", "min_first_shots": 2}
        with mock.patch.object(SM, "analyze_log_window", return_value={"first_shots": 2, "counter_pct": 50.0}):
            self.assertEqual(SM.score(d, [Path("x")], [(0, 1)], 0, {}), 50.0)
        with mock.patch.object(SM, "analyze_log_window", return_value={"first_shots": 1, "counter_pct": 50.0}):
            self.assertIsNone(SM.score(d, [Path("x")], [(0, 1)], 0, {}))
        with mock.patch.object(SM, "analyze_log_window", return_value=None):
            self.assertIsNone(SM.score(d, [], [], 0, {}))

    def test_input_counter_pct_needs_few_releases(self) -> None:
        d = {"score": "input", "metric": "counter_pct", "min_first_shots": 2}
        r = {"first_shots": 9, "counter_pct": 70.0, "moving_pct": 5.0, "release_pct": 25.0}
        with mock.patch.object(SM, "analyze_log_window", return_value=r) as an:
            self.assertEqual(SM.score(d, [Path("x")], [(0, 1)], 0, {}), SM.COUNTER_CAP)
        self.assertEqual(an.call_args.kwargs, {"slide_ms": SM.SLIDE_MS})
        self.assertEqual(SM.counter_gate(70.0, 5.0, 20.0), 70.0)
        self.assertEqual(SM.counter_gate(70.0, None, 21.0), SM.COUNTER_CAP)
        self.assertEqual(SM.counter_gate(70.0, 11.0), SM.COUNTER_CAP)

    def test_self_rated_has_no_measured_score(self) -> None:
        self.assertIsNone(SM.score({}, [], [], 600, 10))


if __name__ == "__main__":
    unittest.main()
