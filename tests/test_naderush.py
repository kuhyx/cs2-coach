import unittest

from coach import nadeaim, nadebias, nadeedge, naderush, nadereview


def row(**kw) -> dict:
    return {"session": "s", "label": "A", "view": "blind", "shown": False, "landed": False, "result": "missed", "spot": 1,
            "land": [100.0, 0.0, 0.0], "dpitch": 18.0, "dyaw": 0.0, "secs": 0.8, "how": "burst", "rush": False} | kw


class TestRush(unittest.TestCase):
    def test_stage_and_evidence(self) -> None:
        self.assertEqual(naderush.stage({"label": "A", "x": 1}), {"label": "A (rushed)", "x": 1})
        self.assertEqual(naderush.evidence([row()]), {})
        ev = naderush.evidence([row(rush=True, dpitch=3.0, dyaw=4.0)])
        self.assertEqual(ev["rushed_throws"], [{"label": "A", "secs": 0.8, "err_deg": 5.0, "result": "missed"}])
        self.assertIn("rushed_note", ev)

    def test_excluded_from_aim(self) -> None:
        a, b = row(rush=True, why="aim 2° HIGHER"), row(why="aim 2° HIGHER")
        self.assertEqual(nadebias.blind([a, b]), [b])
        self.assertEqual(nadeaim.expected([a, row(rush=True)]), [None, None])   # the same burst twice: no SAME MISS
        self.assertEqual(nadeaim.expected([b, row()])[1][0], "SAME MISS AGAIN (2x)")
        self.assertEqual(nadeaim.ranges([a]), {})
        self.assertEqual(nadeedge.expected([a]), [(None, None)])
        self.assertEqual(nadeedge.lineups([row(landed=True, result="landed", dist=1.0, rush=True)])["A"]["gap"], None)
        self.assertEqual(nadereview.throws([a, b])["aimed_misses"], 1)
        self.assertEqual(len(nadereview.throws([a])["rushed_throws"]), 1)

    def test_checks(self) -> None:
        rushed = [row(label="A (rushed)", rush=True, secs=0.55, same_miss=None, bias=None) for _ in range(2)]
        self.assertTrue(all(ok for _, ok in naderush.checks(rushed + [row(secs=0.7, dpitch=20.0)])))
        self.assertFalse(naderush.checks(rushed[:1])[1][1])
        self.assertFalse(naderush.checks(rushed + [row(label="A (rushed)", rush=False, secs=0.55)])[0][1])
        self.assertFalse(naderush.checks(rushed + [row(label="B", rush=True, secs=0.55)])[0][1])
        self.assertFalse(naderush.checks([row(secs=1.0)])[0][1])
        self.assertFalse(naderush.checks(rushed + [row(rush=True, landed=True, secs=0.5)])[0][1])   # a throw that landed is never rushed

    def test_limit(self) -> None:
        self.assertEqual(naderush.SECS, 1.0)   # kuhy, 2026-12-20: "maybe 1 second at most"


if __name__ == "__main__":
    unittest.main()
