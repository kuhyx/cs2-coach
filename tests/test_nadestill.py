"""A shown throw with a jump or feet off the spot is void (NadeDrill LearnStill.cs, review 1798457114)."""
from __future__ import annotations

from coach import nadelearnvoid, nadestill as ns


def row(why: str | None = None, **k: object) -> dict:
    return {"label": "A" + ns.STILL, "shown": True, "view": "learn", "level": "blind", "first": True, "retest": False, "vz": 0,
            "click": None, "drift": [2.0, 0.0], "stand_off": [0.0, 0.0], "learn_void": why is not None, "void_why": why,
            "still_rule_ok": True} | k


FAR = {"stand_off": [40.0, 0.0]}
JUMPTHROW = row(label="J", vz=200, jump_ms=60)
GOOD = [row("jump", vz=158, **FAR), row("feet", **FAR), row("feet", **FAR), row(shown=False, view="hints", level="hints"), JUMPTHROW]


def test_todays_throws():
    assert ns.why({"vz": 153, "stand_off": [0.0, 0.0]}) == "jump"      # Arch
    assert ns.why({"vz": 158, "stand_off": [12.2, -56.9]}) == "jump"   # Garden: both, the jump is said
    assert ns.why({"vz": 0, "stand_off": [9.0, 24.0]}) == "feet"       # Upper Tunnels' feet
    assert ns.why({"vz": 0, "stand_off": [0.0, 0.0]}) is None
    assert ns.why({"vz": 50, "stand_off": [16.0, 0.0]}) is None        # on both limits
    assert ns.why({"vz": None, "stand_off": None}) is None             # stuck


def test_stage():
    got, = ns.stage({"label": "A", "how": "jumpthrow", "stage": "aim"})
    assert got == {"label": "A" + ns.STILL, "how": "throw", "stage": "learn", "move": "standing"}


def test_checks():
    assert all(ok for _, ok in ns.checks(GOOD)) and nadelearnvoid.repeated(GOOD)
    assert all(ok for _, ok in nadelearnvoid.checks(GOOD)[:-2])   # the last two: coach.nadeshown's
    assert not ns.checks([])[0][1]
    assert not ns.checks(GOOD[:3])[0][1]                                      # it never went on
    assert not ns.checks([GOOD[0], GOOD[1], *GOOD[1:]])[0][1]                 # a count for each reason: a 4th shown throw
    assert not ns.checks([row("feet", vz=158, **FAR), *GOOD[1:]])[0][1]       # the feet said with a jump there
    other = {"label": "B"}
    assert not ns.checks([*GOOD, row("feet", **FAR) | other])[1][1]           # another lineup's
    assert not ns.checks([*GOOD, row(**FAR) | other])[1][1]                   # off the spot, not void
    assert ns.checks([*GOOD, row(shown=False, **FAR) | other])[1][1]          # his own throw: not judged here


def test_a_jumpthrow_goes_on():
    assert ns.checks([*GOOD, JUMPTHROW | {"learn_void": True, "click": "right"}])[2][1]   # void for its click, not its jump
    assert not ns.checks([*GOOD, JUMPTHROW | {"void_why": "jump", "learn_void": True}])[2][1]
    assert not ns.checks(GOOD[:-1])[2][1]                                     # none thrown: nothing shown
    assert not ns.checks([*GOOD, row(shown=False, still_rule_ok=False)])[3][1]
    assert not ns.checks([{k: v for k, v in r.items() if k != "still_rule_ok"} for r in GOOD])[3][1]
