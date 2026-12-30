"""coach.strafecover: the walk-in bot out from behind cover, a head hit through a wall gives no weight (review 1798650060)."""
from __future__ import annotations

import unittest

from coach import guntap, strafecover as C, strafeseed
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "StrafeDrill"


def rep(**kw: object) -> dict:
    return {"spot": 1, "label": "Long", "result": "won", "weapon": "weapon_ak47", "dist": 829, "weight": 1.0, "clean": False,
            "cover": None, "cover_u": None, "through_wall": None, "head_dmg": None, "head_usual": None, "test_wall": None} | kw


def wall(**kw: object) -> dict:
    return rep(result="unfinished", through_wall=True, head_dmg=43.2, head_usual=108.0, test_wall=True) | kw


CLEAN = rep(through_wall=False, head_dmg=109, head_usual=108.0, clean=True)


class ChecksTest(unittest.TestCase):
    def ok(self, name: str, reps: list[dict]) -> bool:
        got = dict(C.checks(reps))
        self.assertEqual(list(got), [C.LOGGED, C.WALL])
        return got[name]

    def test_logged(self) -> None:
        good = [rep(), rep(cover="path", cover_u=0), rep(cover="side", cover_u=24), rep(cover="none")]
        self.assertTrue(self.ok(C.LOGGED, good))
        self.assertFalse(self.ok(C.LOGGED, []))
        for bad in (rep(cover="far"), rep(cover="path"), rep(cover="none", cover_u=0), rep(cover_u=8), {"result": "won"}):
            self.assertFalse(self.ok(C.LOGGED, [*good, bad]), bad)

    def test_wall(self) -> None:
        self.assertTrue(self.ok(C.WALL, [CLEAN, wall(), rep(spot=2, weight=3.0), rep(weight=1.5), rep()]))
        self.assertFalse(self.ok(C.WALL, [CLEAN]))                                             # nothing staged
        self.assertFalse(self.ok(C.WALL, [wall(through_wall=False)]))                          # not marked
        self.assertFalse(self.ok(C.WALL, [wall(clean=True)]))
        self.assertFalse(self.ok(C.WALL, [wall(), rep(weight=3.0)]))                           # weighed as a failed rep
        self.assertFalse(self.ok(C.WALL, [wall(head_dmg=60.0, head_usual=150.0)]))             # not the gun's usual damage
        self.assertFalse(self.ok(C.WALL, [wall(), CLEAN | {"through_wall": True}]))            # a clean hit marked
        self.assertFalse(self.ok(C.WALL, [wall(), rep(through_wall=False)]))                   # marked without a head hit

    def test_part_of_the_self_test(self) -> None:
        got = dict(strafeseed.test_checks([wall()]))
        self.assertTrue(got[C.LOGGED] and got[C.WALL])


class ScoreTest(unittest.TestCase):
    def test_counts(self) -> None:
        rows = [wall(t=1), CLEAN | {"t": 2}, rep(t=3, cover="none", label="Pit"), rep(t=4, cover="none", label="Pit"),
                rep(t=5, cover="path", cover_u=90)]
        got = strafeseed.score(rows)
        self.assertEqual((got["through_wall"], got["covered"]), (1, ["Pit"]))

    def test_old_rows(self) -> None:
        got = strafeseed.score([{"result": "won", "moving": False, "stop": "counter", "t": 1}])
        self.assertEqual((got["through_wall"], got["covered"]), (0, []))

    def test_his_hits(self) -> None:
        """His first head hits with the AK at 829 u: 28, 47 and 50 through a wall, 109 and 110 clean."""
        usual = guntap.hit_damage("weapon_ak47", 829, guntap.HEAD)[0]
        self.assertEqual([d < C.WALL_SHARE * usual for d in (28, 47, 50, 109, 110)], [True] * 3 + [False] * 2)


class PluginTest(unittest.TestCase):
    def test_hooks(self) -> None:
        cover, judge = ((PLUGIN / f"StrafeDrill.{n}.cs").read_text() for n in ("Cover", "Judge"))
        self.assertIn(f"WallShare = {C.WALL_SHARE}f", cover)
        self.assertIn("StrafeU = 40f, SideU = 64f", cover)
        for hook in ("ResetCover(me, s);", ".Concat(CoverRow())", "_head == true && _wall != true && ", "var bad = _wall != true && "):
            self.assertIn(hook, judge)


if __name__ == "__main__":
    unittest.main()
