"""coach.gui_data's "review": a match round he reviewed, for the week's review hours."""
from __future__ import annotations

from datetime import date

from coach import gui_data as G
from tests.test_gui_data import Base


class ReviewTest(Base):
    def test_review(self) -> None:
        G.apply("review", {"match": "m1", "tick": 12615, "round": "2", "note": "  wait for the flash  ",
                           "seconds": 312.6, "date": "2026-12-18"})
        G.apply("review", {"match": "m1", "tick": 0, "round": 0, "note": "x", "seconds": 99999})
        G.apply("review", {"match": "m1", "tick": 0, "round": 0, "note": "y", "seconds": 5400})
        got = self.tracker()["reviews"]
        self.assertEqual([{k: v for k, v in r.items() if k not in ("id", "answers", "feedback")} for r in got], [
            {"date": "2026-12-18", "match": "m1", "tick": 12615, "round": 2, "note": "wait for the flash",
             "seconds": 312},
            {"date": date.today().isoformat(), "match": "m1", "tick": 0, "round": 0, "note": "x",
             "seconds": G.REVIEW_MAX_S},
            {"date": date.today().isoformat(), "match": "m1", "tick": 0, "round": 0, "note": "y", "seconds": 5400}])
        ids = [r["id"] for r in got]
        self.assertTrue(all(i.isdigit() for i in ids) and ids == sorted(ids, key=int) and len(set(ids)) == 3)
        # conftest's queue starts nothing: Claude cannot read it, so the app shows no wait
        self.assertEqual({r["feedback"]["status"] for r in got}, {"failed"})
        self.assertEqual(G.state()["match_reviews"], self.tracker()["reviews"])
        ok = {"match": "m1", "tick": 1, "round": 1, "note": "n", "seconds": 1}
        for bad, err in [({"match": ""}, "match and note"), ({"note": "  "}, "match and note"),
                         ({"tick": "x"}, "value"), ({"round": 100}, "range"), ({"seconds": -1}, "range"),
                         ({"date": "18.12"}, "date")]:
            with self.subTest(bad=bad), self.assertRaisesRegex(G.BadRequest, f"^{err}$"):
                G.apply("review", ok | bad)
        self.assertEqual(len(self.tracker()["reviews"]), 3)

    def test_answers_and_claude(self) -> None:
        """His pick per question next to the demo's answer, and Claude's read queued in the background."""
        queue = self.patch(G.roundreview, "queue", return_value=True)
        G.apply("review", {"match": "m1", "tick": 1, "round": 3, "note": "n", "seconds": 5, "answers": [
            {"q": "Who shot first?", "pick": "Him", "demo": "You"}, {"q": "Which?", "pick": "Not sure", "demo": None},
            {"q": "Mate?", "pick": None, "demo": "Too far to trade you"}, "junk"]})
        r = self.tracker()["reviews"][0]
        self.assertEqual(r["answers"], [{"q": "Who shot first?", "pick": "Him", "demo": "You"},
                                        {"q": "Which?", "pick": "Not sure", "demo": None},
                                        {"q": "Mate?", "pick": None, "demo": "Too far to trade you"}])
        self.assertEqual(r["feedback"], {"status": "pending"})
        queue.assert_called_once_with(r["id"])
        self.assertEqual(G.state()["match_reviews"][0]["feedback"], {"status": "pending"})
