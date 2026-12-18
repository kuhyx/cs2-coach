"""coach.strafeflowweapon: the AK only; a cue he was off it for is no stop (review 1797522918)."""
from __future__ import annotations

import unittest

from coach import strafeflow as F
from coach import strafeflowweapon as W
from tests.test_strafeflow import MISS, OFF, played, stop

AK = "weapon_ak47"


class ScoreTest(unittest.TestCase):
    def test_a_cue_off_the_gun_is_no_stop(self) -> None:
        rs = [stop("clean", 1), OFF, stop("clean", 2), MISS, {**OFF, "t": 102.0, "off": 2, "weapon": "none"},
              stop("slow", 0, 400), {"t": 200.0, "event": "complete"}]
        g = F.score(rs)
        self.assertEqual((g["stops"], g["clean"], g["best_streak"], g["off_weapon"], g["cue_missed"], g["results"]),
                         (3, 2, 2, 2, 1, {"clean": 2, "slow": 1}))
        self.assertEqual(F.score(rs, [(500.0, 600.0)])["off_weapon"], 0)
        self.assertTrue(W.off(OFF))
        self.assertFalse(W.off(MISS) or W.off(stop("clean", 1)))


class WeaponChecksTest(unittest.TestCase):
    def failed(self, rs: list[dict]) -> list[str]:
        return [name for name, ok in W.test_checks(rs, AK) if not ok]

    def test_the_self_test_is_off_the_gun_once(self) -> None:
        good = played()
        self.assertEqual(self.failed(good), [])
        self.assertEqual([n for n, ok in F.test_checks(good) if not ok], [])
        cut = "off the AK, the cue was not judged (wrong_weapon)"
        back = "then he was back on the AK and judged again"
        every = "every judged stop was on the AK"
        self.assertEqual(self.failed([r for r in good if not W.off(r)]), [cut])
        self.assertEqual(self.failed([*good, OFF]), [cut])
        self.assertEqual(self.failed([{**r, "weapon": AK} if W.off(r) else r for r in good]), [cut])
        self.assertEqual(self.failed([{**r, "after": 2} if W.off(r) else r for r in good]), [cut])
        knifed = [{**r, "weapon": "weapon_knife"} if r.get("stop") == 4 else r for r in good]
        self.assertEqual(self.failed(knifed), [back, every])
        self.assertEqual(self.failed([r for r in good if (r.get("stop") or 0) <= 3]), [back])
        self.assertEqual(self.failed([OFF]), [back, every])


if __name__ == "__main__":
    unittest.main()
