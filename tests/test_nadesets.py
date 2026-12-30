"""coach.nadesets: lineups thrown from one spot as a set; coach.nadeplan serves a set together."""
from __future__ import annotations

import unittest

from coach import nadeplan as P
from coach import nadesets as S


def s(label: str, pos: list[float] | None, nade: str = "smokegrenade", side: str = "T", **k: object) -> dict:
    return {"label": label, "pos": pos, "nade": nade, "side": side, "land": [len(label), 0.0, 0.0], "source": "book",
            "difficulty": "easy", **k}


def rows(label: str, *stages: str, t: float = 1) -> list[dict]:
    return [{"label": label, "stage": st, "first": True, "landed": True, "t": t} for st in stages]


class SetsTest(unittest.TestCase):
    def test_sets(self) -> None:
        """Same side and grenade, within NEAR, linked through each other; alone or no pos: no set."""
        a, b, c = s("A From Xbox (stand)", [0, 0, 0]), s("B", [60, 0, 0]), s("C", [120, 0, 0])   # C near B only
        far, other = s("far", [500, 0, 0]), s("flash", [0, 0, 0], "flashbang")
        ct, nopos = s("ct", [0, 0, 0], side="CT"), s("nopos", None)
        self.assertEqual(S.sets([a, far, b, other, ct, nopos, c]), [[a, b, c]])
        self.assertEqual(S.sets([a, far]), [])

    def test_tags(self) -> None:
        """Each member: where they stand (its own "From X", else the set's), its call, the others."""
        a = s("T Ct Spawn Smoke From xbox (stand still, left click)", [0, 0, 0], callout="Ct Spawn")
        b = s("Mid doors", [10, 0, 0])
        c = s("Lower From Tunnels", [20, 0, 0])
        lone = s("Window", [900, 0, 0])
        got = S.tags([a, b, c, lone])
        self.assertEqual(set(got), {a["label"], b["label"], c["label"]})
        self.assertEqual(got[a["label"]]["from"], "Xbox")
        self.assertEqual(got[b["label"]]["from"], "Xbox")   # none of its own: the set's first
        self.assertEqual(got[c["label"]]["from"], "Tunnels")
        self.assertEqual(got[a["label"]]["call"], "CT SPAWN")
        self.assertEqual(got[a["label"]]["siblings"], [{"label": "Mid doors", "call": "MID DOORS", "land": b["land"], "ang": None},
                                                       {"label": c["label"], "call": "LOWER FROM TUNNELS", "land": c["land"], "ang": None}])
        self.assertEqual(S.tags([a, {**b, "ang": [-9.0, 4.0]}])[a["label"]]["siblings"][0]["ang"], [-9.0, 4.0])   # WrongAim.cs
        x, y = s("x", [0, 0, 0]), s("y", [1, 0, 0])
        self.assertEqual(S.tags([x, y])["x"]["from"], "this spot")

    def test_plan_serves_a_set_together(self) -> None:
        """A lineup under way brings its set right after it, each at its own stage; the new ones it
        brings count as new; a set that does not fit waits; no lineup twice."""
        going = s("going From Xbox", [0, 0, 0])
        sib_new, sib_done = s("sib new", [10, 0, 0]), s("sib done", [20, 0, 0])
        solo, fresh = s("solo", [900, 0, 0]), s("fresh", [1900, 0, 0])
        ss = [going, sib_new, sib_done, solo, fresh]
        done = ("learn", "learn", "aim", "aim", "call", "call")
        past = rows("going From Xbox", "learn", t=3) + rows("sib done", *done, t=2) + rows("solo", "learn", t=1)
        got = P.plan(ss, past, size=6, new=2)
        self.assertEqual([(x["label"], x["plan"], x["stage"]) for x in got],
                         [("solo", "going", "learn"), ("going From Xbox", "going", "learn"), ("sib new", "new", "learn"),
                          ("sib done", "review", "call"), ("fresh", "new", "learn")])
        self.assertEqual(got[1]["set"]["from"], "Xbox")
        self.assertEqual([o["label"] for o in got[2]["set"]["siblings"]], ["going From Xbox", "sib done"])
        self.assertNotIn("set", got[0])
        # the set's new sibling took one of new=1: no other new one
        self.assertEqual([x["label"] for x in P.plan(ss, past, size=6, new=1)],
                         ["solo", "going From Xbox", "sib new", "sib done"])
        # 3 do not fit in 2: the set waits, the lone one and the rest fill in
        self.assertEqual([x["label"] for x in P.plan(ss, past, size=2, new=1)], ["solo", "sib new", "sib done"])
        self.assertEqual(P.plan([going], [], size=2)[0]["plan"], "new")
        # two under way in one set: the set once, the second in it at its place
        both = past + rows("sib new", "learn", t=9)
        self.assertEqual([(x["label"], x["plan"]) for x in P.plan(ss, both, size=4, new=0)],
                         [("solo", "going"), ("going From Xbox", "going"), ("sib new", "going"), ("sib done", "review")])


if __name__ == "__main__":
    unittest.main()
