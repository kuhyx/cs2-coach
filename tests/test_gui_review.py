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
        self.assertEqual(self.tracker()["reviews"], [
            {"date": "2026-12-18", "match": "m1", "tick": 12615, "round": 2, "note": "wait for the flash",
             "seconds": 312},
            {"date": date.today().isoformat(), "match": "m1", "tick": 0, "round": 0, "note": "x",
             "seconds": G.REVIEW_MAX_S},
            {"date": date.today().isoformat(), "match": "m1", "tick": 0, "round": 0, "note": "y", "seconds": 5400}])
        self.assertEqual(G.state()["match_reviews"], self.tracker()["reviews"])
        ok = {"match": "m1", "tick": 1, "round": 1, "note": "n", "seconds": 1}
        for bad, err in [({"match": ""}, "match and note"), ({"note": "  "}, "match and note"),
                         ({"tick": "x"}, "value"), ({"round": 100}, "range"), ({"seconds": -1}, "range"),
                         ({"date": "18.12"}, "date")]:
            with self.subTest(bad=bad), self.assertRaisesRegex(G.BadRequest, f"^{err}$"):
                G.apply("review", ok | bad)
        self.assertEqual(len(self.tracker()["reviews"]), 3)
