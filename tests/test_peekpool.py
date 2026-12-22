"""coach.peekpool: spots cleared clean twice in a row rest 7 days, his next duels fill in, rechecks."""
from __future__ import annotations

import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from coach import history, peekpool, peekreplay

SPOTS = [{"label": f"S{i}", "me": {"weapon": "weapon_ak47"}} for i in range(15)]


def rows(label: str, *results: str, counted: bool = True) -> list[dict]:
    return [{"label": label, "result": r, "counted": counted and r == "won"} for r in results]


def sess(day: str, *rs: list[dict], mp: str = "de_dust2") -> dict:
    return {"date": day, "map": mp, "rows": [r for x in rs for r in x]}


CLEAN = rows("S0", "won", "won")


class CleanTest(unittest.TestCase):
    def test_cleared_with_every_rep_counted(self) -> None:
        self.assertTrue(peekpool.clean(CLEAN, "S0", 2))
        self.assertTrue(peekpool.clean([*CLEAN, *rows("S0", "timeout_afk")], "S0", 2))  # away: no rep
        self.assertIsNone(peekpool.clean(CLEAN, "S1", 2))  # not played there
        self.assertIsNone(peekpool.clean(rows("S0", "timeout_afk"), "S0", 2))
        self.assertFalse(peekpool.clean(rows("S0", "won"), "S0", 2))  # not cleared
        self.assertFalse(peekpool.clean(rows("S0", "won", "lost", "won", "won"), "S0", 2))  # a loss
        self.assertFalse(peekpool.clean(rows("S0", "won", "timeout_unseen", "won"), "S0", 2))
        self.assertFalse(peekpool.clean([*CLEAN, *rows("S0", "won", counted=False)], "S0", 2))  # body first, moving, hinted


class RetireTest(unittest.TestCase):
    def test_two_clean_sessions_in_a_row_retire_it_for_7_days(self) -> None:
        two = [sess("2026-12-17", CLEAN), sess("2026-12-18", CLEAN)]
        self.assertEqual(peekpool.retired(["S0", "S1"], two, "de_dust2", "2026-12-19", 2), {"S0": "2026-12-18"})
        self.assertEqual(peekpool.retired(["S0"], two, "de_dust2", "2026-12-24", 2), {"S0": "2026-12-18"})
        self.assertEqual(peekpool.retired(["S0"], two, "de_dust2", "2026-12-25", 2), {})  # 7 days later: back
        self.assertEqual(peekpool.retired(["S0"], two, "de_mirage", "2026-12-19", 2), {})  # another map's
        self.assertEqual(peekpool.retired(["S0"], two[:1], "de_dust2", "2026-12-19", 2), {})  # once only

    def test_its_own_last_sessions_count(self) -> None:
        lost = rows("S0", "lost", "won", "won")
        other = sess("2026-12-17", rows("S1", "won"))  # S0 not played: no break
        self.assertEqual(peekpool.retired(["S0"], [sess("2026-12-16", CLEAN), other, sess("2026-12-18", CLEAN)],
                                          "de_dust2", "2026-12-19", 2), {"S0": "2026-12-18"})
        self.assertEqual(peekpool.retired(["S0"], [sess("2026-12-16", CLEAN), sess("2026-12-17", lost), sess("2026-12-18", CLEAN)],
                                          "de_dust2", "2026-12-19", 2), {})
        self.assertEqual(peekpool.retired(["S0"], [sess("2026-12-16", CLEAN), sess("2026-12-17", CLEAN), sess("2026-12-18", lost)],
                                          "de_dust2", "2026-12-19", 2), {})  # a recheck lost: back in the pool

    def test_past_from_history(self) -> None:
        lines = [{"drill": "peeks", "date": "2026-12-17", "map": "de_dust2", "why": "logged",
                  "rows": [*CLEAN, {"event": "complete"}, "bad"]},
                 {"drill": "peeks", "date": "2026-12-18", "map": "de_dust2", "why": "crashed", "rows": CLEAN},
                 {"drill": "peeks", "date": "2026-12-18", "map": "de_dust2", "why": "no_join", "rows": []},
                 {"drill": "xhair", "date": "2026-12-18", "map": "de_dust2", "rows": CLEAN}]
        history.HISTORY.write_text("".join(json.dumps(x) + "\n" for x in lines))  # conftest: a temp file
        self.assertEqual(peekpool.past(), [{"date": "2026-12-17", "map": "de_dust2", "rows": CLEAN}])


class PickTest(unittest.TestCase):
    def test_no_history_the_first_12(self) -> None:
        took, plan = peekpool.pick(SPOTS, "de_dust2", 2, [], "2026-12-19")
        self.assertEqual([s["label"] for s in took], [f"S{i}" for i in range(12)])
        self.assertEqual(plan, {"pool": 12, "retired": [], "filled": [], "recheck": []})
        took, _ = peekpool.pick(SPOTS, "de_dust2", 2, None, "2026-12-19")  # his history: empty here
        self.assertEqual(len(took), 12)

    def test_retired_ones_leave_his_next_duels_fill_in(self) -> None:
        both = [*CLEAN, *rows("S3", "won", "won"), *rows("S5", "won", "lost", "won", "won")]
        past = [sess("2026-12-17", both), sess("2026-12-18", both), sess("2026-12-18", CLEAN, mp="de_mirage")]
        took, plan = peekpool.pick(SPOTS, "de_dust2", 2, past, "2026-12-19")
        labels = [s["label"] for s in took]
        self.assertEqual(labels, ["S1", "S2", "S4", "S5", "S6", "S7", "S8", "S9", "S10", "S11", "S12", "S13"])
        self.assertEqual(plan, {"pool": 12, "retired": ["S0", "S3"], "filled": ["S12", "S13"], "recheck": []})
        self.assertFalse(any("recheck" in s for s in took))

    def test_every_third_session_rechecks_the_longest_retired_at_the_end(self) -> None:
        past = [sess("2026-12-15", CLEAN, rows("S2", "won", "won")), sess("2026-12-16", CLEAN, rows("S2", "won", "won")),
                sess("2026-12-17", rows("S1", "won", "won"), rows("S4", "won", "won")),
                sess("2026-12-18", rows("S1", "won", "won"), rows("S4", "won", "won"))]
        took, plan = peekpool.pick(SPOTS, "de_dust2", 2, past, "2026-12-19")  # the 5th: none
        self.assertEqual(plan["recheck"], [])
        took, plan = peekpool.pick(SPOTS, "de_dust2", 2, [sess("2026-12-14", [])] + past, "2026-12-19")  # the 6th
        self.assertEqual(plan["recheck"], ["S0", "S2"])
        self.assertEqual([(s["label"], s.get("recheck")) for s in took[-3:]], [("S14", None), ("S0", True), ("S2", True)])
        self.assertEqual(len(took), 13)  # 11 left in the pool, then the 2 rechecks

    def test_a_map_with_every_spot_retired_is_no_sessions(self) -> None:
        few = SPOTS[:2]
        now = date.today()  # replay_maps reads the clock: fixed dates failed from 2026-12-25 on
        past = [sess((now - timedelta(days=n)).isoformat(), CLEAN, rows("S1", "won", "won")) for n in (2, 1)]
        self.assertFalse(peekpool.live(few, "de_dust2", 2, past, now.isoformat()))
        self.assertTrue(peekpool.live(few, "de_dust2", 2, past, (now + timedelta(days=6)).isoformat()))
        with tempfile.TemporaryDirectory() as tmp:
            for mp in ("de_dust2", "de_mirage"):
                peekreplay.replay_file(mp, Path(tmp)).write_text(json.dumps(few))
            self.assertEqual(peekreplay.replay_maps(["de_dust2", "de_mirage", "de_nuke"], Path(tmp), past), ["de_mirage"])


class SessionTest(unittest.TestCase):
    def test_session_json_takes_the_pool_and_says_its_plan(self) -> None:
        today = date.today()
        past = [sess((today - timedelta(days=d)).isoformat(), CLEAN) for d in (3, 2, 1)]
        with tempfile.TemporaryDirectory() as tmp:
            peekreplay.replay_file("de_dust2", Path(tmp)).write_text(json.dumps(SPOTS))
            s = peekreplay.session("de_dust2", folder=Path(tmp), past=past)
        self.assertEqual([x["label"] for x in s["spots"]], [f"S{i}" for i in range(1, 13)])
        self.assertEqual(s["plan"], {"pool": 12, "retired": ["S0"], "filled": ["S12"], "recheck": []})
        self.assertTrue(all(x["limit"] > 0 for x in s["spots"]))
