import unittest

from coach import peekburst, peekcounterreview, peeksideways as s


def rep(left, label="Long Doors", **kw):
    return {"t": 1.0, "result": "lost", "label": label, "weapon": "weapon_ak47",
            "first_off": None if left is None else [2.0, left]} | kw


class Sideways(unittest.TestCase):
    def test_median_and_shares_per_spot_and_in_all(self):
        g = s.score([rep(8), rep(10), rep(-1), rep(0), rep(-6, "B")])["first_side"]
        self.assertEqual((g["bullets"], g["left_pct"], g["right_pct"]), (5, 40, 40))
        self.assertEqual(g["spots"]["Long Doors"], {"med_left_u": 4.0, "bullets": 4, "left_pct": 50, "right_pct": 25})
        self.assertEqual(g["spots"]["B"]["med_left_u"], -6)

    def test_left_out(self):
        rows = [rep(5, weapon="weapon_awp"), rep(5, weapon="weapon_ssg08"), rep(5, first_target="other"),
                rep(5, result="timeout_afk"), rep(None), {"event": "timeup"}]
        self.assertEqual(s.score(rows), {"first_side": None})
        self.assertEqual(s.line(s.score(rows)), "")

    def test_outside_the_windows(self):
        self.assertIsNone(s.score([rep(5)], [(100.0, 200.0)])["first_side"])
        self.assertEqual(s.score([rep(5)], [(0.0, 2.0)])["first_side"]["bullets"], 1)

    def test_line(self):
        self.assertEqual(s.line(s.score([rep(8), rep(8), rep(8), rep(-3, "B"), rep(0.2, "C")])),
                         "first bullet: 80 % left (of 5); B median 3 u right (0 % left, 100 % right of 1); "
                         "C median 0 u (100 % left, 0 % right of 1); "
                         "Long Doors median 8 u left (100 % left, 0 % right of 3)")
        self.assertTrue(s.line(s.score([rep(-8)])).startswith("first bullet: 100 % right (of 1)"))

    def test_score_and_review(self):
        self.assertEqual(peekburst.score([rep(8)])["first_side"]["left_pct"], 100)
        h = [{"drill": "peeks", "date": "2027-01-02", "rows": [rep(8)]}, {"drill": "trade", "rows": [rep(8)]},
             {"drill": "peeks", "rows": []}]
        self.assertEqual(s.facts(h), ["2027-01-02: " + s.line(s.score([rep(8)]))])
        self.assertIn(s.facts(h)[0], peekcounterreview.facts(h))
