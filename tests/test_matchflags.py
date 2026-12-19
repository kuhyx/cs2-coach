"""coach.matchflags: one kind per moment, the leak that repeats, and a varied list to watch."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from datetime import date
from pathlib import Path

from coach import matchflags as F

PLAN = {"drills": [{"id": "strafe"}, {"id": "flashes", "from": "2026-12-18"}, {"id": "timings", "off": True},
                   {"id": "peeks"}]}


def m(tick: int, *kinds: str, won: bool | None = False, score: float = 1.0) -> dict:
    return {"tick": tick, "round": tick // 1000, "place": "Mid", "killer_weapon": "ak47", "won": won,
            "mate_dist": 300, "seen_by": 1, "nades": ["HE"] if "utility" in kinds else [],
            "reasons": {k: f"{k} why" for k in kinds}, "score": {k: score for k in kinds}}


class KindTest(unittest.TestCase):
    def test_kind_and_counts(self) -> None:
        self.assertEqual(F.kind(m(1, "opening", "moving")), "moving")  # the more concrete fault first
        self.assertEqual(F.kind(m(1, "utility", "save")), "utility")  # a gun not saved: its grenades first
        self.assertEqual(F.counts([m(1, "alone"), m(2, "utility"), m(3, "utility")]), {"utility": 2, "alone": 1})

    def test_drill(self) -> None:
        day = date(2026, 12, 19)
        self.assertEqual(F.drill("utility", PLAN, day), "flashes")
        self.assertIsNone(F.drill("utility", PLAN, date(2026, 12, 1)))  # flashes not in play yet
        self.assertIsNone(F.drill("alone", PLAN, day))  # timings is off
        self.assertEqual(F.drill("crossfire", PLAN, day), "peeks")


class RecentTest(unittest.TestCase):
    def test_recent(self) -> None:
        d = Path(tempfile.mkdtemp())
        for i, (name, body) in enumerate([("a", {"death_kinds": {"alone": 2}}), ("b", "{bad"), ("c", {}),
                                          ("now", {"death_kinds": {"x": 1}})]):
            (d / f"{name}.json").write_text(body if isinstance(body, str) else json.dumps(body))
            os.utime(d / f"{name}.json", (i, i))
        self.assertEqual(F.recent("now.dem", d), [{"alone": 2}, {}])
        self.assertEqual(F.recent("now.dem", d, n=1), [{}])
        self.assertEqual(F.recent("x.dem", Path(tempfile.mkdtemp()) / "none"), [])


class PickTest(unittest.TestCase):
    def pick(self, ms: list[dict], before: list | None = None) -> tuple:
        return F.pick(ms, before or [], PLAN, date(2026, 12, 19))

    def test_nothing_to_watch(self) -> None:
        self.assertEqual(self.pick([]), ([], None, {}))
        self.assertEqual(self.pick([m(1, "other")]), ([], None, {"other": 1}))

    def test_leak_first_then_other_kinds(self) -> None:
        ms = [m(1000 * i, "utility", won=i == 1, score=i) for i in range(1, 7)]
        ms += [m(10_000, "moving"), m(11_000, "moving"), m(12_000, "moving"), m(13_000, "alone"), m(14_000, "other")]
        flags, leak, c = self.pick(ms)
        self.assertEqual(c, {"utility": 6, "moving": 3, "alone": 1, "other": 1})
        self.assertEqual(leak, {"kind": "utility", "label": "Dying with utility", "count": 6, "of": 11,
                                "cue": F.KINDS["utility"][2], "drill": "flashes", "practice": None})
        # the leak's 2 clearest (lost rounds, higher score), 1 alone (read wrong) and 2 moving (read right),
        # 2 more of the leak to fill up: the leak by tick, then alone before moving
        self.assertEqual([(f["death_tick"], f["kind"], f["leak"]) for f in flags], [
            (3000, "utility", True), (4000, "utility", True), (5000, "utility", True), (6000, "utility", True),
            (13_000, "alone", False), (10_000, "moving", False), (11_000, "moving", False)])
        f = flags[0]
        self.assertEqual((f["tick"], f["cmd"], f["why"], f["also"], f["held"], f["mate_dist"]),
                         (3000 - F.LEAD, f"demo_gototick {3000 - F.LEAD}", "utility why", [], ["HE"], 300))

    def test_ties_go_to_his_recent_matches_and_top_up(self) -> None:
        ms = [m(1, "alone"), m(2, "alone", "spot"), m(3, "moving"), m(4, "moving")]
        flags, leak, _ = self.pick(ms, [{"moving": 3}, {"alone": 1}])
        self.assertEqual(leak["kind"], "moving")
        self.assertEqual([f["kind"] for f in flags], ["moving", "moving", "alone", "alone"])
        self.assertEqual(flags[3]["also"], ["spot why"])
        self.assertEqual(self.pick(ms)[1]["kind"], "moving")  # no history: KINDS order
        eco = self.pick([m(1, "save"), m(2, "save"), m(3, "moving")])[1]  # economy: a step for the next match
        self.assertEqual((eco["kind"], eco["drill"], eco["practice"]), ("save", None, F.PRACTICE["save"]))
        self.assertEqual(self.pick([m(1, "anti_eco")], [])[1]["practice"], F.PRACTICE["anti_eco"])
        self.assertEqual({k for k, v in F.KINDS.items() if v[0] == "economy"}, set(F.PRACTICE))
        many = [m(i, "moving") for i in range(9)]
        self.assertEqual(len(self.pick(many)[0]), F.FLAGS)  # one kind only: topped up with it


if __name__ == "__main__":
    unittest.main()
