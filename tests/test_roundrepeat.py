"""coach.roundrepeat: from a week's 3rd flag of a kind he reads right, "Same as round X?" first."""
from __future__ import annotations

import time
import unittest
from datetime import date

from coach import roundrepeat as R

MON = time.mktime(date(2026, 12, 14).timetuple()) + 3600  # a Monday


def match(i: str, day: int, flags: list[tuple[int, str | None]], mp: str = "de_dust2") -> dict:
    """Match `i` played `day` days after MON, flags (round, kind) at tick round * 1000, each with a guide."""
    t = MON + day * 86400
    return {"_id": i, "_played": t, "_date": date.fromtimestamp(t).isoformat(), "map": mp,
            "flagged_rounds": [{"tick": n * 1000, "round": n, "kind": k, "guide": {"questions": []}} for n, k in flags]}


def review(i: str, m: str, rnd: int, read: str = "Correct. You moved.", answers: list | None = None,
           status: str = "done", tick: int | None = None) -> dict:
    return {"id": i, "match": m, "tick": rnd * 1000 if tick is None else tick, "round": rnd,
            "note": "stop first", "answers": answers or [], "feedback": {"status": status, "read": read}}


class RightTest(unittest.TestCase):
    def test_reads_that_agree(self) -> None:
        for read in ("Correct. x", "Good read.", "Your read is right.", "Mostly right.", "Mostly correct.",
                     "  right on"):
            self.assertTrue(R.right(review("1", "m", 1, read)), read)
        for read in ("Fair. x", "Partly right.", "Your four picks all match the demo. But", ""):
            self.assertFalse(R.right(review("1", "m", 1, read)), read)
        self.assertFalse(R.right(review("1", "m", 1, status="pending")))
        self.assertFalse(R.right({"id": "1"}))

    def test_a_wrong_pick_or_a_quick_yes_is_no_base(self) -> None:
        ok = [{"q": "Who?", "pick": "You", "demo": "You"}, {"q": "Why?", "pick": "x", "demo": None}]
        self.assertTrue(R.right(review("1", "m", 1, answers=ok)))
        self.assertFalse(R.right(review("1", "m", 1, answers=ok + [{"q": "Still?", "pick": "Still", "demo": "Moving"}])))
        yes = [{"q": "Same as round 4?", "pick": "Yes", "demo": None}]
        self.assertTrue(R.quick(review("1", "m", 1, answers=yes)))
        self.assertFalse(R.quick(review("1", "m", 1, answers=ok)))
        no = [{"q": "Same as round 4?", "pick": "No", "demo": None}] + ok
        self.assertFalse(R.quick(review("1", "m", 1, answers=no)))
        self.assertTrue(R.right(review("1", "m", 1, answers=no)))
        self.assertFalse(R.right(review("1", "m", 1, answers=yes)))


class MarkTest(unittest.TestCase):
    def test_third_of_a_kind_he_read_right(self) -> None:
        m = match("a", 0, [(6, "moving"), (14, "moving"), (16, "moving"), (17, "moving"), (10, "crosshair"), (3, None)])
        R.mark([m], [review("r1", "a", 14)])
        fl = {f["round"]: f for f in m["flagged_rounds"]}
        self.assertEqual([n for n, f in fl.items() if "repeat_of" in f], [16, 17])
        self.assertEqual(fl[16]["repeat_of"], {"id": "r1", "match": "a", "round": 14})
        self.assertEqual(fl[17]["guide"]["confirm"], {
            "q": "Same as round 14?", "options": ["Yes", "No"], "of": "r1", "earlier": "stop first",
            "read": "Correct. You moved.", "note": "Same as round 14: stop first"})
        self.assertNotIn("confirm", fl[14]["guide"])  # reviewed: reopened, the full guide

    def test_across_matches_of_one_week_names_the_match(self) -> None:
        a = match("a", 0, [(7, "moving")])
        b = match("b", 1, [(4, "moving"), (9, "utility")], mp="de_mirage")
        c = match("c", 6, [(2, "moving")])
        nxt = match("d", 7, [(1, "moving"), (2, "moving"), (5, "moving")])  # the next Monday: a new count
        R.mark([a, b, c, nxt], [review("r1", "a", 7), review("r2", "b", 4, "Good read."),
                                review("x", "gone", 1), review("y", "b", 99, tick=1)])
        self.assertEqual(c["flagged_rounds"][0]["repeat_of"], {"id": "r2", "match": "b", "round": 4})
        self.assertEqual(c["flagged_rounds"][0]["guide"]["confirm"]["q"], "Same as round 4 (Mirage, 2026-12-15)?")
        self.assertFalse(any("repeat_of" in f for m in (a, b, nxt) for f in m["flagged_rounds"]))

    def test_no_read_right_no_repeat(self) -> None:
        m = match("a", 0, [(1, "moving"), (2, "moving"), (3, "moving")])
        m["flagged_rounds"][2]["guide"] = None
        R.mark([m], [review("r1", "a", 1, "Fair.")])
        self.assertFalse(any("repeat_of" in f for f in m["flagged_rounds"]))
        R.mark([m], [review("r1", "a", 1)])  # no guide: marked, nothing to ask
        self.assertEqual(m["flagged_rounds"][2]["repeat_of"]["id"], "r1")
        self.assertIsNone(m["flagged_rounds"][2]["guide"])
        R.mark([], [])
        R.mark([{"_id": "z", "_played": MON}], [review("r", "z", 1)])
