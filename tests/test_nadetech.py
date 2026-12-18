"""coach.nadetech: new lineups by technique in kuhy's order, the next unlocked at 3 at "call"."""
from __future__ import annotations

import unittest

from coach import nadeplan as P
from coach import nadetech as T


def s(label, how="throw", move="standing", click="left", land=None, **kw):
    return {"label": label, "source": "book", "difficulty": "medium", "side": "T", "nade": "smokegrenade",
            "callout": label.upper(), "how": how, "move": move, "click": click} | ({"land": land, "radius": 90.0} if land else {}) | kw


def at_call(label, t=1):
    """Rows that bring `label` to "call" (not mastered)."""
    return [{"label": label, "stage": st, "first": True, "landed": True, "t": t} for st in ("learn", "learn", "aim", "aim")]


class TechniqueTest(unittest.TestCase):
    def test_of(self) -> None:
        """0 stand still left click, 1 crouch, 2 standing jumpthrow, 3 crouch jumpthrow, 4 right or both click."""
        self.assertEqual([T.of(x) for x in (s("a"), s("b", move="crouching"), s("c", "jumpthrow"),
                                            s("d", "jumpthrow", "crouching"), s("e", click="right"),
                                            s("f", "jumpthrow", click="both"), {"how": "throw"})], [0, 1, 2, 3, 4, 4, 0])

    def test_current(self) -> None:
        book = [s("a"), s("b"), s("c"), s("d"), s("cr", move="crouching"), s("j", "jumpthrow")]
        at = dict.fromkeys(["a", "b", "c", "d", "cr", "j"], "learn")
        self.assertEqual(T.current(book, at, set()), (0, "standing throws, 0/3 at call"))
        at |= {"a": "call", "b": "call"}
        self.assertEqual(T.current(book, at, set()), (0, "standing throws, 2/3 at call"))
        at |= {"c": "call"}
        self.assertEqual(T.current(book, at, set()), (1, "crouch throws, 0/1 at call"))   # the map has 1 crouch throw
        self.assertEqual(T.current(book, at, {"cr"}), (2, "jumpthrows, 0/1 at call"))   # it waits: on to the next
        at |= {"cr": "call", "j": "call"}
        self.assertEqual(T.current(book, at, {"cr"}), (4, None))   # at call though waiting: counted; none of 3, 4
        self.assertEqual(T.current([], {}, set()), (4, None))


class PlanTest(unittest.TestCase):
    def test_new_ones_by_technique(self) -> None:
        """Review 1797595598: plan() ordered new lineups by difficulty, so a jumpthrow came second."""
        book = [s("jump", "jumpthrow", difficulty="easy"), s("right", click="right", difficulty="easy"),
                s("stand1"), s("crouch", move="crouching"), s("stand2"), s("stand3", difficulty="hard")]
        got = P.plan(book, [])
        self.assertEqual([x["label"] for x in got], ["stand1", "stand2", "stand3"])   # standing only, all fit
        self.assertEqual({x["technique"] for x in got}, {"standing throws, 0/3 at call"})
        rows = at_call("stand1") + at_call("stand2") + at_call("stand3")
        got = P.plan(book, rows)
        self.assertEqual([x["label"] for x in got], ["stand1", "stand2", "stand3", "crouch"])
        self.assertEqual(got[0]["technique"], "crouch throws, 0/1 at call")
        rows += at_call("crouch")
        self.assertEqual([x["label"] for x in P.plan(book, rows, size=6, new=2)][-1:], ["jump"])   # not "right" yet
        rows += at_call("jump")
        got = P.plan(book, rows)   # no crouch jumpthrow on the map: on to right click
        self.assertEqual((got[-1]["label"], got[-1]["technique"]), ("right", "right and both click throws, 0/1 at call"))
        self.assertNotIn("technique", P.plan(book, rows + at_call("right"))[0])   # every one unlocked

    def test_under_way_goes_on_and_a_locked_sibling_waits(self) -> None:
        """A jumpthrow under way stays; a set's never-thrown jumpthrow sibling waits until unlocked."""
        here = {"pos": [0.0, 0.0, 0.0]}
        book = [s("stand", **here, land=[0.0, 0.0, 0.0]), s("jump", "jumpthrow", **here, land=[900.0, 0.0, 0.0]),
                s("old", "jumpthrow", land=[0.0, 900.0, 0.0])]
        rows = at_call("stand")[:1] + at_call("old")[:1]
        got = P.plan(book, rows)
        self.assertEqual([(x["label"], x["plan"]) for x in got], [("stand", "going"), ("old", "going")])
        self.assertEqual(got[0]["set"]["siblings"][0]["label"], "jump")   # still named: a wrong_lineup is still read


if __name__ == "__main__":
    unittest.main()
