"""coach.nadeways: lineups landing on one spot, one way at a time; coach.nadeplan serves them so."""
from __future__ import annotations

import unittest

from coach import nadeplan as P
from coach import nadeways as W


def s(label: str, land: list[float] | None, how: str = "throw", move: str = "standing", diff: str = "medium",
      nade: str = "smokegrenade", side: str = "T", **k: object) -> dict:
    return {"label": label, "land": land, "radius": 90.0, "how": how, "move": move, "difficulty": diff, "nade": nade,
            "side": side, "source": "book", "callout": "Window", **k}


def rows(label: str, *stages: str, t: float = 1) -> list[dict]:
    return [{"label": label, "stage": st, "first": True, "landed": True, "t": t} for st in stages]


MASTER = ("learn", "learn", "aim", "aim", "call", "call")


class WaysTest(unittest.TestCase):
    def test_key(self) -> None:
        """Standing < crouching < standing jumpthrow < crouch jumpthrow, then easy < medium < hard."""
        order = [s("cj", None, "jumpthrow", "crouching", "easy"), s("sj", None, "jumpthrow"), s("ct", None, move="crouching"),
                 s("hard", None, diff="hard"), s("odd", None, diff="?"), s("easy", None, diff="easy")]
        self.assertEqual([x["label"] for x in sorted(order, key=W.key)], ["easy", "odd", "hard", "ct", "sj", "cj"])

    def test_ways(self) -> None:
        """Same side and grenade, landing within 1.5 x radius (linked through each other); the
        mastered ones and the easiest not yet mastered are served, the others wait."""
        jump, cart = s("jump", [0, 0, 0], "jumpthrow"), s("cart", [100, 0, 0])
        under = s("under", [200, 0, 0], move="crouching")   # 200 off jump, 100 off cart: linked
        far, ct, flash = s("far", [400, 0, 0]), s("ct", [0, 0, 0], side="CT"), s("flash", [0, 0, 0], nade="flashbang")
        book = [jump, far, cart, ct, flash, s("none", None), under]
        self.assertEqual(W.ways(book, set()), ({"jump", "under"}, {"cart": [1, 3]}))
        self.assertEqual(W.ways(book, {"cart"}), ({"jump"}, {"cart": [1, 3], "under": [2, 3]}))
        self.assertEqual(W.ways(book, {"cart", "under", "jump"}), (set(), {"cart": [1, 3], "under": [2, 3], "jump": [3, 3]}))
        self.assertEqual(W.ways(book, set(), {"cart"}), ({"jump", "cart"}, {"under": [2, 3]}))   # cart blinds him: the next way is served
        self.assertEqual(W.ways(book, {"cart"}, {"cart"}), ({"jump", "cart"}, {"under": [2, 3]}))   # even mastered
        self.assertEqual(W.ways(book, {"cart"}, {"under"}), ({"under"}, {"cart": [1, 3], "jump": [3, 3]}))   # the next after it
        norad = [{**s(k, [0, 0, 0]), "radius": None} for k in "ab"]   # no radius: no landing spot
        self.assertEqual(W.ways(norad, set()), (set(), {}))
        self.assertEqual(W.call({"callout": "Smoke: Window", "ways": [2, 3]})["callout"], "Smoke: Window, 2 of 3 ways")
        self.assertEqual(W.call({"callout": "Smoke: Mid"}), {"callout": "Smoke: Mid"})

    def test_plan_one_way_at_a_time(self) -> None:
        """Of a landing spot only the easiest not yet mastered, under way or new; it says "1 of 3 ways";
        once mastered it is a review and the next unlocks, a harder one under way waits till then."""
        jump, cart, under = s("jump", [0, 0, 0], "jumpthrow"), s("cart", [10, 0, 0]), s("under", [20, 0, 0], diff="hard")
        lone = s("lone", [900, 0, 0], callout="Mid")   # all standing: no technique locked (coach.nadetech)
        book = [jump, cart, under, lone]
        got = P.plan(book, rows("jump", "learn"))
        self.assertEqual([(x["label"], x["plan"], x["callout"]) for x in got],
                         [("cart", "new", "Smoke: Window, 1 of 3 ways"), ("lone", "new", "Smoke: Mid")])
        self.assertEqual(got[0]["ways"], [1, 3])
        self.assertNotIn("ways", got[1])
        got = P.plan(book, rows("jump", "learn") + rows("cart", *MASTER, t=2))
        self.assertEqual([(x["label"], x["plan"], x["callout"]) for x in got],
                         [("lone", "new", "Smoke: Mid"), ("under", "new", "Smoke: Window, 2 of 3 ways"),   # a new call first
                          ("cart", "review", "Smoke: Window, 1 of 3 ways")])

    def test_a_set_sibling_waits_for_its_landing_spot(self) -> None:
        """coach.nadesets with nadeways: a lineup under way brings its set, except a sibling whose
        landing spot has another way not yet mastered: that one waits; the rest of the set comes."""
        going = s("going From Xbox", [5000, 0, 0], pos=[0, 0, 0], callout="Ct Spawn")
        sib = s("sib jump", [0, 0, 0], "jumpthrow", pos=[10, 0, 0])            # Window, the harder way
        sib2 = s("sib mid", [3000, 0, 0], pos=[20, 0, 0], callout="Mid")
        easy = s("easy window", [10, 0, 0], diff="easy", pos=[2000, 0, 0])   # Window, the easiest way
        got = P.plan([going, sib, sib2, easy], rows("going From Xbox", "learn") + rows("easy window", "learn"), new=0)
        self.assertEqual([x["label"] for x in got], ["going From Xbox", "sib mid", "easy window"])
        self.assertEqual([o["label"] for o in got[0]["set"]["siblings"]], ["sib jump", "sib mid"])   # wrong_lineup still knows it


if __name__ == "__main__":
    unittest.main()

    def test_plan_skips_a_lineup_that_blinds_him(self) -> None:
        """coach.nadeselfflash: his latest exact-angle throw of it blinded him over 1 s: another way of its
        landing is served in its place, a lone one not at all."""
        cart, under, lone = s("cart", [10, 0, 0]), s("under", [20, 0, 0], diff="hard"), s("lone", [900, 0, 0], callout="Mid")
        blind = [{"label": k, "view": "learn", "self_blind_s": 2.1, "stage": "learn", "first": True, "landed": True, "t": 1}
                 for k in ("cart", "lone")]
        self.assertEqual([x["label"] for x in P.plan([cart, under, lone], [])], ["cart", "lone"])
        got = P.plan([cart, under, lone], blind)
        self.assertEqual([(x["label"], x["callout"]) for x in got], [("under", "Smoke: Window, 2 of 2 ways")])
