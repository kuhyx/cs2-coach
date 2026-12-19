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

    def test_stage(self) -> None:
        car = {"label": "CT A Car Bottom Flash(x)", "nade": "flashbang", "pos": [1, 2, 3]}
        smoke = {**car, "nade": "smokegrenade"}
        got = S.stage([smoke, {**car, "label": "Other flash"}, car])
        self.assertEqual(got, [{**car, "label": car["label"] + S.SELF, "stage": "learn"}])
        self.assertTrue(got[0]["label"].endswith(nadetest.LEARN))   # a learn copy to the self-test's other checks
        self.assertEqual(S.stage([smoke]), [])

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
