"""coach.nadeselfflash: a flash that blinds him where he threw it (the plugin's SelfFlash.cs)."""
from __future__ import annotations

import unittest

from coach import nadeselfflash as S
from coach import nadetest


def row(label: str, blind: float | None, **k: object) -> dict:
    return {"label": label, "nade": "flashbang" if blind is not None else "smokegrenade", "view": "learn",
            "self_blind_s": blind, "how": "burst"} | k


class SelfFlash(unittest.TestCase):
    def test_tags(self) -> None:
        self.assertEqual(S.tags([row("A", 2.1), row("B", 1.0), row("C", 0.4), row("D", None)]), {"A"})   # over LIMIT only
        self.assertEqual(S.tags([row("A", 2.1), row("A", 0.0)]), set())   # a later learn throw that is safe clears it
        self.assertEqual(S.tags([row("A", 0.0), row("A", 1.5)]), {"A"})
        self.assertEqual(S.tags([row("A", 3.0, view="blind"), row("B", 3.0)]), {"B"})   # only the exact angles
        self.assertEqual(S.tags([]), set())

    def test_tags_blind_and_call_in_the_landed_range(self) -> None:
        car = "CT A Car Bottom Flash(Pistol Round Setup) (stand still, left click)"   # review 1797862708: 5.1 s on 3 of 3, none at learn
        aim = lambda view, p, y, b=5.1, **k: row(car, b, view=view, session="s", result="landed", grade="centred", dpitch=p, dyaw=y) | k  # noqa: E731
        real = [aim("blind", -0.9, 2.7), aim("blind", -0.7, 2.7), aim("call", -0.4, 2.8)]
        self.assertEqual(S.tags(real), {car})
        self.assertEqual(S.tags(real + [aim("call", -0.5, 2.7, 0.3)]), set())   # a later good throw that is safe clears it
        self.assertEqual(S.tags(real + [aim("blind", 9.0, 9.0, 0.3, result="missed", grade=None)]), {car})   # off the range: not his lineup's blind
        self.assertEqual(S.tags(real + [aim("hints", -0.5, 2.7, 0.3)]), {car})   # a hints throw counts no more than before
        self.assertEqual(S.tags(real[:2]), set())   # two landings: no landed range yet (nadefragile.CENTRED_MIN)
        self.assertEqual(S.tags([{**r, "session": f"s{i}"} for i, r in enumerate(real)]), set())   # the range is a session's

    def test_stage(self) -> None:
        far = {"label": f"CT {S.SPOT}(x)", "nade": "flashbang", "pos": [1, 2, 3], "ang": [28.6, 127.3]}
        car = {**far, "label": f"CT {S.CAR}(x)", "pos": [4, 5, 6], "ang": [12.0, 90.5]}
        smoke = {**car, "nade": "smokegrenade"}
        got = S.stage([smoke, {**car, "label": "Other flash"}, car, far])
        self.assertEqual(got, [{**far, "label": far["label"] + S.SELF, "stage": "learn"},
                               {**car, "label": car["label"] + S.FACE, "stage": "learn", "ang": [S.PITCH, 90.5]}])   # CAR, straight up
        self.assertTrue(all(s["label"].endswith(nadetest.LEARN) for s in got))   # learn copies to the self-test's other checks
        self.assertEqual([S.stage([smoke]), S.stage([far]), S.stage([car])], [[], [], []])

    def test_checks(self) -> None:
        lab = "F" + S.SELF
        ok = lambda rows: S.checks(rows)[0][1]   # noqa: E731
        other = row("S", None)
        self.assertTrue(ok([other, row(lab, 0.0), row(lab, 2.1), row("G", 1.2)]))
        self.assertTrue(ok([row(lab, 1.2), row(lab, None, nade="flashbang", how="stuck")]))   # a stuck throw read none
        self.assertFalse(ok([other]))                              # the staged flash never thrown
        self.assertFalse(ok([row(lab, None, nade="flashbang")]))   # no self_blind_s on a flashbang's burst
        self.assertFalse(ok([row(lab, 1.0), row("S", 1.0, nade="smokegrenade")]))   # one on a smoke
        self.assertFalse(ok([row(lab, -1.0)]))
        self.assertIn(S.checks([other])[0], nadetest.test_checks([other]))   # in the self-test's checks

    def test_face_checks(self) -> None:
        car, face = "F" + S.SELF, "F" + S.FACE
        ok = lambda rows: S.checks(rows)[1][1]   # noqa: E731
        self.assertTrue(ok([row(car, 0.3, t=1), row(face, 2.5, t=2), row(face, 1.9, t=3)]))
        self.assertIn("[2.5]", S.checks([row(car, 0.3), row(face, 2.5)])[1][0])   # the measured blinds in its name
        self.assertTrue(ok([row(car, 0.3), row(face, 2.5), row(face, 0.0, view="blind")]))   # a blind throw: not the exact angles
        off = row(face, 1.0, stand_off=[0, 40])   # thrown off the spot (the self-test moves its retest)
        self.assertTrue(ok([row(car, 0.3, t=1), row(face, 2.5, t=2), off]))
        self.assertFalse(ok([row(car, 0.3, t=1), row(face, 2.5, t=2), off | {"stand_off": [0, 2]}]))   # on the spot: it clears the tag
        self.assertFalse(ok([row(car, 0.3), row(face, 0.9)]))   # under LIMIT
        self.assertFalse(ok([row(car, 0.3), row(face, 2.5), row(face, None)]))
        self.assertFalse(ok([row(car, 0.3)]))   # never thrown
        self.assertFalse(ok([row(face, 2.5)]))   # no other way to serve
        self.assertFalse(ok([row(car, 2.0), row(face, 2.5)]))   # both bad: the plan serves neither

    def test_face_checks_plan_over_every_row(self) -> None:
        car, face = "F" + S.SELF, "F" + S.FACE   # e2e 2026-12-22: SELF's learn drift miss read 1.8 s
        land = lambda b, **k: row(car, b, view="blind", session="s", result="landed", grade="centred", dpitch=0, dyaw=0) | k  # noqa: E731
        rows = [row(car, 1.8, session="s", result="missed", dpitch=2, dyaw=0, t=1), land(0.3, t=2), land(0.7, t=3),
                row(face, 2.1, session="s", result="landed", dpitch=0, dyaw=0, t=4)]
        every = rows + [land(0.3, t=5, promoted=True)]   # its 3rd landing: a promoted lap rep
        self.assertFalse(S.checks(rows)[1][1])   # 2 landings: no landed range, the learn miss keeps SELF tagged
        self.assertTrue(S.checks(rows, every)[1][1])   # the real plan's rows: the range clears it
        self.assertEqual(S.checks(rows, every)[0], S.checks(rows)[0])   # the other checks keep `rows`
        self.assertEqual(S.checks(rows, every)[1][0], S.checks(rows)[1][0])
