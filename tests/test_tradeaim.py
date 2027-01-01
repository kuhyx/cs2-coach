"""The trade drill's "Aim toward" (review 1797865499) and "Look left as you walk" (review 1798831481): coach.tradeaim
and the plugin's Model.Aim.cs, TradeDrill.Aim.cs."""
from __future__ import annotations

import unittest

from coach import tradeaim as A
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "TradeDrill"


def rep(off: float | None = 60.0, **kw: object) -> dict:
    return {"spot": 3, "lap": 2, "result": "traded", "cue_off_deg": off, "killer_place": "Extended A", "aim": None, "look": None, **kw}


def sight(yaw: float | None, **kw: object) -> dict:
    """A rep that started on target, the killer `yaw` beside his view (+ left) when the line opened."""
    return rep(8.0, saw_yaw_deg=yaw, **kw)


def said(*reps: dict) -> str | None:
    return A.aimed(list(reps))[-1]


class RuleTest(unittest.TestCase):
    def test_two_reps_off_target_name_the_place_from_lap_two(self) -> None:
        self.assertEqual(said(rep(lap=1), rep(lap=1), rep()), "Extended A")
        self.assertIsNone(said(rep(lap=1), rep(lap=1), rep(lap=1)))         # still the first lap
        self.assertIsNone(said(rep(), rep()))                               # one rep behind it
        self.assertIsNone(said(rep(20.0), rep(), rep()))
        self.assertIsNone(said(rep(), rep(20.0), rep()))
        self.assertIsNone(said(rep(), rep(45.0), rep()))                    # over 45, not at it
        self.assertIsNone(said(rep(), rep(None), rep()))                    # no angle logged
        self.assertEqual(said(rep(20.0), rep(), rep(), rep(10.0)), "Extended A")  # the last 2 before the rep

    def test_each_spot_has_its_own_two(self) -> None:
        self.assertIsNone(said(rep(), rep(spot=4), rep()))
        self.assertEqual(said(rep(), rep(10.0, spot=4), rep(), rep()), "Extended A")

    def test_no_place_no_sentence(self) -> None:
        self.assertIsNone(said(rep(killer_place=""), rep(killer_place=""), rep()))

    def test_a_hinted_or_p250_rep_keeps_its_line(self) -> None:
        self.assertIsNone(said(rep(), rep(), rep(hint=True)))
        self.assertIsNone(said(rep(), rep(), rep(scaffold=True)))

    def test_reps_that_do_not_count_leave_the_two(self) -> None:
        for other in (rep(0.0, result="void"), rep(0.0, result="afk"), rep(0.0, scaffold=True)):
            self.assertEqual(said(rep(), rep(), other, rep()), "Extended A")
        self.assertIsNone(said(rep(), rep(result="void"), rep()))

    def test_the_self_tests_check(self) -> None:
        def ok(*rows: dict) -> list[bool]:
            return [v for _, v in A.checks(list(rows))]
        self.assertEqual(ok(rep(), rep(), rep(aim="Extended A")), [True, False])
        self.assertEqual(ok(sight(40.0), sight(40.0), sight(2.0, look="left")), [True, True])
        self.assertEqual(ok(rep(), rep(), rep()), [False, False])                   # not said
        self.assertEqual(ok(sight(40.0), sight(40.0), sight(2.0)), [False, False])
        self.assertEqual(ok(rep(aim="Extended A")), [False, False])                 # said too soon
        self.assertEqual(ok({"spot": 3, "lap": 1}), [False, False])                 # an old plugin's row
        self.assertEqual(ok(), [False, False])


def looks(*reps: dict) -> str | None:
    return A.looked(list(reps))[-1]


class LookTest(unittest.TestCase):
    def test_two_reps_with_him_to_one_side_name_it_from_lap_two(self) -> None:
        self.assertEqual(looks(sight(55.0, lap=1), sight(40.0, lap=1), sight(None)), "left")
        self.assertEqual(looks(sight(-31.0), sight(-60.0), sight(None)), "right")
        self.assertIsNone(looks(sight(55.0, lap=1), sight(55.0, lap=1), sight(55.0, lap=1)))  # still the first lap
        self.assertIsNone(looks(sight(55.0), sight(55.0)))                          # one rep behind it
        self.assertIsNone(looks(sight(30.0), sight(55.0), sight(None)))             # over 30, not at it
        self.assertIsNone(looks(sight(55.0), sight(-55.0), sight(None)))            # a side each
        self.assertIsNone(looks(sight(55.0), sight(55.0, spot=4), sight(None)))     # each spot has its own two

    def test_it_stays_until_two_in_a_row_have_him_near_the_crosshair(self) -> None:
        told = (sight(55.0), sight(55.0))
        for later in ((5.0,), (20.0, 20.0), (5.0, 20.0, 14.0), (15.0, 15.0), (5.0, -55.0), (-55.0,)):
            self.assertEqual(looks(*told, *map(sight, later), sight(None)), "left", later)
        self.assertIsNone(looks(*told, sight(14.0), sight(-14.0), sight(None)))
        self.assertEqual(looks(*told, sight(-55.0), sight(-55.0), sight(None)), "right")  # the other side now

    def test_reps_with_no_line_or_that_do_not_count_add_nothing(self) -> None:
        for other in (sight(None), sight(0.0, result="void"), sight(0.0, result="afk"), sight(0.0, scaffold=True),
                      {k: v for k, v in sight(0.0).items() if k != "saw_yaw_deg"}):
            self.assertEqual(looks(sight(55.0), other, sight(55.0), sight(None)), "left", other)

    def test_a_hinted_or_p250_rep_keeps_its_line(self) -> None:
        self.assertIsNone(looks(sight(55.0), sight(55.0), sight(55.0, hint=True)))
        self.assertIsNone(looks(sight(55.0), sight(55.0), sight(55.0, scaffold=True)))
        self.assertEqual(looks(sight(55.0, hint=True), sight(55.0, hint=True), sight(None)), "left")  # its angle counts

    def test_the_walk_takes_the_places_slot(self) -> None:
        both = rep(saw_yaw_deg=55.0, cue_off_deg=90.0)
        self.assertEqual(said(rep(), rep(), rep()), "Extended A")
        self.assertIsNone(said(both, both, rep()))


class PluginTest(unittest.TestCase):
    def test_the_rule_is_the_plugins(self) -> None:
        model = (PLUGIN / "Model.Aim.cs").read_text()
        for s in (f"AimOffDeg = {A.AIM_OFF_DEG:g}f, LookOffDeg = {A.LOOK_OFF_DEG:g}f, LookDoneDeg = {A.LOOK_DONE_DEG:g}f;",
                  f"AimLap = {A.AIM_LAP};", f"Repeat(-1f, {A.AIM_REPS} * spots)", "Lap < AimLap",
                  "CueOffs[2 * i] <= AimOffDeg || CueOffs[2 * i + 1] <= AimOffDeg", "new float[3 * Count]",
                  "a > LookOffDeg && b > LookOffDeg", "a < -LookOffDeg && b < -LookOffDeg",
                  "MathF.Abs(a) < LookDoneDeg && MathF.Abs(b) < LookDoneDeg", "!Looking || Lap < AimLap",
                  "Looks: Looks.ToArray()", "k.Looks.CopyTo(Looks, 0)"):
            self.assertIn(s, model + (PLUGIN / "Model.cs").read_text())

    def test_the_wait_says_it_and_the_row_logs_it(self) -> None:
        aim = (PLUGIN / "TradeDrill.Aim.cs").read_text()
        for s in ("own ? null : _progress?.LookSide();", "own || _walkSide != null ? null : _progress?.AimPlace();",
                  '_d.Console($"Aim toward {_aim}: its last 2 reps started', '_d.Console($"Look {_walkSide} as you walk:'):
            self.assertIn(s, aim)
        big = (PLUGIN / "TradeDrill.Big.cs").read_text()
        for s in ('_walkSide is { } side ? $"Look {side} as you walk" : _aim is { } aim ? $"Aim toward {aim}" : "Your mate is about to go down"',
                  '["aim"] = _aim, ["look"] = _walkSide, ["saw_yaw_deg"] = _sawYaw'):
            self.assertIn(s, big)
        main = (PLUGIN / "TradeDrill.cs").read_text()
        self.assertIn("Aim();", main)
        master = (PLUGIN / "TradeDrill.Master.cs").read_text()
        for s in ('Record(result == "traded", result, _sawS, _cueOff,', "_progress.NoteSight(_sawYaw);"):
            self.assertIn(s, master)
        self.assertIn("_sawYaw = YawOff(me, Killer());", (PLUGIN / "TradeDrill.Seen.cs").read_text())


if __name__ == "__main__":
    unittest.main()
