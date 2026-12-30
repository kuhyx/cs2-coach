"""coach.nadevz: a jumpthrow lineup's speed reference from his own landed throws (review 1797683317)."""
from __future__ import annotations

import unittest

from coach import nadesuspect, nadetest, nadevz as V

JT = {"label": "T Long (jumpthrow)", "how": "jumpthrow", "vel": [0.0, 0.0, 280.0], "source": "book"}


def row(vz: object, landed: bool = True, label: str = JT["label"], **k: object) -> dict:
    return {"label": label, "landed": landed, "vz": vz} | k


class Range(unittest.TestCase):
    def test_his_landed_range_after_min(self) -> None:
        rows = [row(126), row(211), row(150), row(300, landed=False), row(0), row(None), row(140, label="T Other")]
        self.assertEqual(V.ok(JT["label"], rows), [126.0, 211.0])
        self.assertIsNone(V.ok(JT["label"], rows[:2]))          # under MIN landed
        self.assertIsNone(V.ok(JT["label"], [row(126), row(130), {"label": JT["label"], "landed": True}]))   # before Release.cs

    def test_mark_only_jumpthrows(self) -> None:
        rows = [row(126), row(211), row(150), *(row(130, label="T Stand") for _ in range(3))]
        stand = {"label": "T Stand", "how": "throw", "vel": [0.0, 0.0, 0.0]}
        jumped = {"label": "T Stand", "vel": [0.0, 0.0, 250.0]}   # a habit that jumps: Spot.Jumps by its vel
        fresh = {**JT, "label": "T New"}
        self.assertEqual(V.mark([JT, stand, jumped, fresh], rows),
                         [{**JT, "vz_ok": [126.0, 211.0]}, stand, {**jumped, "vz_ok": [130.0, 130.0]}, fresh])
        self.assertFalse(V.jumps({"label": "x"}))

    def test_empty(self) -> None:
        self.assertTrue(V.empty(""))
        self.assertTrue(V.empty("up 149 u/s, the lineup's 280"))
        self.assertFalse(V.empty("aim 1° LOWER, up 149 u/s, the lineup's 280"))
        self.assertFalse(V.empty("released 31 ms before the jump (up 148 u/s, the lineup's 280)"))
        self.assertFalse(V.empty("up 260 u/s, your landed 126-211"))   # measured against his own: a reason
        self.assertFalse(V.empty(None))   # an old row: no why logged

    def test_suspect_takes_a_speed_only_why_as_empty(self) -> None:
        """Review 1797683317's spot 3: 4 misses 110-115 u off, together, the why only the speed."""
        spot = {"label": "T Window", "source": "book", "land": [1000.0, 0.0, 0.0], "radius": 90.0}
        a = {"label": "T Window", "landed": False, "why": "up 149 u/s, the lineup's 280", "land": [1110.0, 0.0, 0.0], "dist": 110.0}
        b = {**a, "why": "up 122 u/s, the lineup's 280", "land": [1110.0, 5.0, 0.0], "dist": 110.1}
        self.assertTrue(nadesuspect.suspect(spot, [a, b]))
        self.assertFalse(nadesuspect.suspect(spot, [a, {**b, "why": "up 260 u/s, your landed 126-211"}]))
        # ...unless he has landed on its target: then the target is right (the Long smoke's 10 at 1-14 u)
        hit = {"label": "T Window", "landed": True, "land": [1005.0, 0.0, 0.0], "dist": 5.0}
        self.assertTrue(nadesuspect.reached(spot, [hit]))
        self.assertFalse(nadesuspect.suspect(spot, [a, b, hit]))
        far_hit = {**hit, "land": [1080.0, 0.0, 0.0], "dist": 80.0}   # on the ring, past NEAR
        old = {**hit, "dist": 300.0}   # landed at an older target (nadecal staged it again since)
        for h in (far_hit, old, {**hit, "landed": False}, {**hit, "label": "x"}, {**hit, "land": None}, {**hit, "dist": None}):
            self.assertFalse(nadesuspect.reached(spot, [h]))
            self.assertTrue(nadesuspect.suspect(spot, [a, b, h]))
        marked = nadesuspect.mark([{**JT, "land": [0.0, 0.0, 0.0], "radius": 90.0}], [row(126), row(211), row(150)])
        self.assertEqual(marked[0]["vz_ok"], [126.0, 211.0])

    def test_the_self_test_stages_his_range(self) -> None:
        self.assertGreater(V.TEST_VZ, V.TEST_OK[1] + 30.0)   # over the plugin's VzTol: it is named
        self.assertTrue(V.TEST_IN[0] <= V.TEST_VZ <= V.TEST_IN[1])   # inside: the timing is not named

    def test_inside_never_blames_the_timing(self) -> None:
        """Review 1797862708: a late release at his normal speed is no reason; the miss names its aim."""
        miss = row(V.TEST_VZ, landed=False, label="A (held)", jump_ms=60.0, why="aim 20° more RIGHT")
        ok = lambda rows: V.inside(rows, " (held)")[0][1]   # noqa: E731
        self.assertTrue(ok([miss, row(V.TEST_VZ, label="A (held)", jump_ms=60.0), {**miss, "jump_ms": 10.0, "why": ""}]))
        self.assertFalse(ok([]))
        self.assertFalse(ok([{**miss, "jump_ms": None}]))   # no late throw: nothing shown
        self.assertFalse(ok([{**miss, "why": "aim 20° more RIGHT, released 60 ms after the jump"}]))
        self.assertFalse(ok([{**miss, "jump_ms": -60.0, "why": "released 60 ms before the jump"}]))
        self.assertFalse(ok([{**miss, "why": ""}]))   # the miss must still say why

    def test_widen(self) -> None:
        """Review 1798458821: A Short, learned that day, landed at 186, 125 and 173 u/s up."""
        self.assertIsNone(V.widen(None, [186, 125]))
        self.assertEqual(V.widen([120, 150], [186, 125]), [120, 150])   # under MIN: the plan's
        self.assertEqual(V.widen(None, [186, 125, 173]), [125, 186])
        self.assertEqual(V.widen([130, 190], [186, 125, 173]), [125, 190])

    def test_session_widens_the_range(self) -> None:
        def thrown(ok: object, vz: float = 200, landed: bool = True, **k: object) -> dict:
            return row(vz, landed, jump_ms=60, vz_ok=ok, vz_rule_ok=True, how_fixed=False, stand_rule_ok=True, why=None if landed else "") | k
        late = "released 60 ms after the jump (up 200 u/s, your landed 120-150)"
        day = [thrown([120, 150], landed=False, why=late), *(thrown([120, 150]) for _ in range(3)), thrown([120, 200], landed=False)]
        stand = row(0, label="T Stand", jump_ms=None, vz_ok=None, vz_rule_ok=True, how_fixed=False, stand_rule_ok=True)
        def ok(rows: list[dict]) -> list[bool]:
            return [good for _, good in V.session(rows)[:2]]
        self.assertEqual(ok([*day, stand, {"event": "jump_blocked", "label": JT["label"]}, {"landed": False, "how": "stuck", "label": JT["label"]}]), [True, True])
        fresh = [thrown(None, vz) for vz in (186, 125, 173)]   # the plan gave none
        self.assertEqual(ok([*fresh, thrown([125, 186], 147, landed=False)]), [True, True])
        self.assertEqual(ok([*fresh, thrown(None, 147, landed=False)]), [False, True])   # its own landings not counted
        self.assertEqual(ok(day[:4]), [False, True])   # none widened: nothing shown
        self.assertEqual(ok([*day[:4], {**day[4], "why": late}]), [False, True])   # the jump blamed inside the range
        self.assertEqual(ok([*day, {**stand, "vz_rule_ok": False}]), [True, False])
        self.assertEqual(ok([]), [False, False])

    def test_checks(self) -> None:
        why = f"released 60 ms after the jump (up {V.TEST_VZ:.0f} u/s, your landed 120-150), right click, the lineup: left click"
        miss = {"label": "A" + nadetest.CLIMB, "landed": False, "vz": V.TEST_VZ, "why": why}
        hit = {**miss, "landed": True, "why": None}
        other = {"label": "A", "landed": False, "vz": 0, "why": "aim 1° LOWER"}
        def ok(rows: list[dict]) -> bool:
            return V.checks(rows, nadetest.CLIMB)[0][1]
        self.assertTrue(ok([miss, hit, other]))
        self.assertFalse(ok([other]))                                   # no jumpthrow copy thrown
        self.assertFalse(ok([{**miss, "vz": 0}, hit]))                 # its speed not the fake's
        self.assertFalse(ok([{**miss, "why": "released 60 ms after the jump"}, hit]))   # the speed not named
        self.assertFalse(ok([hit]))                                     # no miss to name it on


class Standing(unittest.TestCase):
    def test_rule(self) -> None:
        self.assertTrue(V.standing([0, 0, 49.0]))
        self.assertFalse(V.standing([0, 0]))
        self.assertFalse(V.standing([0, 0, 0, 144]))

    def test_rows(self) -> None:
        def got(*rows: dict) -> bool:
            return V.fixed(list(rows))[0][1]

        def throw(fixed: object = False, vz: object = 0, landed: bool = True) -> dict:
            return row(vz, landed, how_fixed=fixed, stand_rule_ok=True)

        three = [throw(), throw(), throw()]
        self.assertTrue(got(*three, throw(True), throw(True, 144, False), {"label": "x"}))
        self.assertTrue(got(throw(vz=None)))
        self.assertFalse(got(*three[:2], throw(True)))          # too soon
        self.assertFalse(got(*three, throw(True), throw()))     # it went back
        self.assertFalse(got(throw(None)))                      # not logged
        self.assertFalse(got(row(0, how_fixed=False)))          # the rule not replayed
        self.assertFalse(got())


if __name__ == "__main__":
    unittest.main()
