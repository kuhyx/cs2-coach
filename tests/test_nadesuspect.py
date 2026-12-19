"""coach.nadesuspect: a book lineup whose target may be off; its rows left out of the score and
the ladder, nadecal staging it again, and the self-test's release checks (Release.cs)."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import nadedrill as nd
from coach import nadeplan, nadesuspect as S, nadetest
from tests.test_nadecal import CAL, lineup

SPOT = {"label": "T Window", "source": "book", "land": [1000.0, 0.0, 0.0], "radius": 100.0}


def miss(land, why="", label="T Window", **k) -> dict:
    """A miss at SPOT's target as the plugin logs it: dist from that target."""
    dist = round(((land[0] - 1000.0) ** 2 + land[1] ** 2 + land[2] ** 2) ** 0.5, 1)
    return {"label": label, "landed": False, "why": why, "land": list(land), "dist": dist} | k


class Suspect(unittest.TestCase):
    def test_two_clean_misses_together_off_the_ring(self) -> None:
        a, b = miss([1150.0, 0.0, 0.0]), miss([1150.0, 19.0, 0.0])
        self.assertEqual(S.clean(SPOT, [a, b]), [a, b])
        self.assertTrue(S.suspect(SPOT, [a, b]))
        self.assertFalse(S.suspect(SPOT, [a]))                                 # one is no pattern
        self.assertFalse(S.suspect(SPOT, [a, miss([1150.0, 21.0, 0.0])]))     # past NEAR: his hands, not the target
        self.assertFalse(S.suspect(SPOT, [a, miss([1150.0, 0.0, 0.0], "aim 1.0° higher")]))   # a why: his throw
        self.assertFalse(S.suspect(SPOT, [a, miss([1150.0, 0.0, 0.0], None)]))   # an old row: no why logged
        self.assertFalse(S.suspect(SPOT, [a, {**b, "landed": True}]))
        self.assertFalse(S.suspect(SPOT, [a, miss([1150.0, 0.0, 0.0], label="T Other")]))
        self.assertFalse(S.suspect(SPOT, [a, {**b, "land": None}, {**b, "dist": None}, {**b, "land": [1, 2]}]))
        near = [miss([1050.0, 0.0, 0.0]), miss([1050.0, 5.0, 0.0])]   # on the ring: landed (radius 100)
        self.assertFalse(S.suspect(SPOT, near))
        # thrown at an older target (nadecal staged it again since): its dist is not from today's
        old = [{**a, "dist": 300.0}, {**b, "dist": 300.0}]
        self.assertEqual(S.clean(SPOT, old), [])
        self.assertTrue(S.suspect(SPOT, [{**a, "dist": a["dist"] + S.SAME}, b]))
        # back off the wall in front of him (the plugin's Bounce.cs): the wall stopped them, no target
        back = [{**a, "result": "bounced"}, {**b, "result": "bounced"}]
        self.assertEqual(S.clean(SPOT, back), [])
        self.assertFalse(S.suspect(SPOT, back))
        self.assertTrue(S.suspect(SPOT, [{**a, "result": "missed"}, b]))

    def test_mark_and_labels(self) -> None:
        rows = [miss([1150.0, 0.0, 0.0]), miss([1150.0, 1.0, 0.0])]
        habit = {**SPOT, "source": "demo"}
        other = {**SPOT, "label": "T Other"}
        self.assertEqual(S.mark([SPOT, habit, other], rows),
                         [{**SPOT, "target_suspect": True}, habit, {**other, "target_suspect": False}])
        self.assertEqual(S.restage([SPOT, habit, other], rows), {"T Window": None})   # no release logged
        self.assertEqual(S.restage([SPOT], []), {})

    def test_his_burst_needs_2_release_logged_misses_together(self) -> None:
        a, b, c = (miss([1150.0, y, 0.0], vz=0) for y in (0.0, 10.0, 20.0))
        self.assertEqual(S.burst(SPOT, [a, b, c]), [1150.0, 10.0, 0.0])   # b has both within NEAR
        self.assertEqual(S.burst(SPOT, [a, miss([1300.0, 0.0, 0.0], vz=0)]), None)   # apart: no target
        self.assertEqual(S.burst(SPOT, [a, miss([1150.0, 0.0, 0.0])]), None)   # one before Release.cs
        self.assertEqual(S.burst(SPOT, []), None)
        self.assertEqual(S.restage([SPOT], [a, b]), {"T Window": [1150.0, 5.0, 0.0]})

    def test_session_marks_its_spots(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(nadeplan, "past_rows", return_value=[miss([1150.0, 0.0, 0.0])] * 2) as past, \
                mock.patch.object(nadeplan, "plan", side_effect=lambda ss, rows, **_: ss):
            nd.spot_file("de_mirage", Path(tmp)).write_text(json.dumps([SPOT]))
            s = nd.session("de_mirage", Path(tmp))
            every = nd.session("de_mirage", Path(tmp), every=True)
        past.assert_called_once_with("de_mirage")   # every (the self-test's): no past rows
        self.assertTrue(s["spots"][0]["target_suspect"])
        self.assertNotIn("target_suspect", every["spots"][0])

    def test_score_and_stage_leave_suspect_rows_out(self) -> None:
        r = {"landed": True, "first": True, "dist": 10.0, "stage": "aim"}
        sus = {**r, "landed": False, "dist": 150.0, "suspect": True}
        self.assertEqual({k: v for k, v in nd.score([r, sus]).items() if k in ("throws", "tried", "landed", "dist")},
                         {"throws": 2, "tried": 1, "landed": 1, "dist": 10.0})
        self.assertEqual(nadeplan.stage([r, r, r, r, {**sus, "stage": "call"}]), ("call", 0))   # its miss does not send it back
        self.assertEqual(nadeplan.stage([r, r, r, r, {**sus, "stage": "call", "suspect": False}])[0], "aim")


class Nadecal(unittest.TestCase):
    def test_a_suspect_lineup_is_staged_again_at_his_burst(self) -> None:
        """Never at the test server's (CS:GO's formula, 94-151 u off cs2util's real bursts)."""
        e = {k: v for k, v in lineup("Window").items() if k != "approx"} | {"land": [1000.0, 0.0, 0.0]}
        book = {"de_mirage": [e, {**e, "name": "Jungle", "how": "jumpthrow"}, {**e, "name": "Cat"}, {**e, "name": "Door"}]}
        win, cat, door = (f"T {n} (stand still, left click)" for n in ("Window", "Cat", "Door"))
        jungle = "T Jungle (jumpthrow)"
        got = {win: [1100.04, 0.0, 5.0], jungle: [3000.0, 0.0, 0.0], cat: [1010.0, 0.0, 0.0]}
        his = {win: [1120.0, 0.0, 5.0], jungle: [1500.0, 0.0, 0.0], cat: None}
        said: list[str] = []
        self.assertEqual(CAL.apply("de_mirage", book, got, said.append, suspects=his), 1)
        self.assertEqual([x["land"] for x in book["de_mirage"]], [[1120.0, 0.0, 5.0]] + [[1000.0, 0.0, 0.0]] * 3)
        self.assertEqual(said, [f"  {win}: target suspect, his burst 120 from cs2util's: staged again there",
                                f"  {jungle}: target suspect, his burst 500 from cs2util's  << FAR, kept: check it by hand",
                                f"  {cat}: target suspect, kept: no 2 of his throws logged with their release burst together yet",
                                f"  no burst: {door}"])

    def test_main_stages_a_suspect_at_his_burst(self) -> None:
        e = {k: v for k, v in lineup("Window").items() if k != "approx"} | {"land": [1000.0, 0.0, 0.0]}
        win = "T Window (stand still, left click)"
        mine = [{**miss([1150.0, 0.0, 0.0], label=win, vz=0), "map": "de_mirage"},
                {**miss([1150.0, 2.0, 0.0], label=win, vz=0), "map": "de_mirage"}]
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(CAL.e2e, "main", return_value=0), \
                mock.patch.object(CAL.nadeplan, "past_rows", return_value=mine), \
                mock.patch("builtins.print"):
            f = Path(tmp) / "b"
            CAL.save({"de_mirage": [e]}, f)
            self.assertEqual(CAL.main(["de_mirage"], f), 0)
            self.assertEqual(nd.load_book(f)["de_mirage"][0]["land"], [1150.0, 1.0, 0.0])


class ReleaseChecks(unittest.TestCase):
    def test_release_checks(self) -> None:
        why = f"aim 1.0° higher, released {nadetest.JUMP_MS:.0f} ms after the jump, right click, the lineup: left click"
        climb = {"label": "A" + nadetest.CLIMB, "landed": False, "jump_ms": nadetest.JUMP_MS, "click": "right",
                 "why": why, "suspect": False}
        plain = {"label": "A", "landed": True, "jump_ms": None, "click": None, "suspect": False}
        sus = {**plain, "label": "B" + nadetest.SUSPECT, "suspect": True}
        wrong = {**plain, "label": "A" + nadetest.WRONG, "landed": False, "first": True, "result": "wrong_lineup",
                 "wrong_lineup": "A", "why": "you threw A, aim 1.0° higher"}
        good = [climb, {**climb, "landed": True, "why": None}, plain, sus, wrong]
        def ok(rows: list[dict]) -> list[bool]:
            return [x for _, x in nadetest.release_checks(rows, rows)]
        self.assertEqual(ok(good), [True, True, True])
        self.assertEqual(ok([]), [False, False, False])
        self.assertEqual(ok([{**climb, "jump_ms": None}, *good[1:]]), [False, True, True])
        self.assertEqual(ok([{**climb, "click": "left"}, *good[1:]]), [False, True, True])
        self.assertEqual(ok([{**climb, "why": "aim 1.0° higher"}, *good[1:]]), [False, True, True])
        self.assertEqual(ok([{**climb, "why": None}, *good[1:]]), [False, True, True])
        self.assertEqual(ok([*good[:2], {**plain, "click": "left"}, {**sus, "jump_ms": 50.0},
                            {**wrong, "click": "left"}]), [False, True, True])   # no throw without them
        self.assertEqual(ok([*good[:3], {**sus, "suspect": False}, wrong]), [True, False, True])
        self.assertEqual(ok([*good, {**plain, "suspect": True}]), [True, False, True])
        self.assertEqual(ok(good[:3]), [True, False, False])
        # the wrong lineup: a first throw, named by the sibling, its why first; no other row names one
        self.assertEqual(ok([*good[:4], {**wrong, "first": False}]), [True, True, False])
        self.assertEqual(ok([*good[:4], {**wrong, "wrong_lineup": "B"}]), [True, True, False])
        self.assertEqual(ok([*good[:4], {**wrong, "why": "aim 1.0° higher"}]), [True, True, False])
        self.assertEqual(ok([*good, {**plain, "wrong_lineup": "A"}]), [True, True, False])


if __name__ == "__main__":
    unittest.main()
