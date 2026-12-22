"""A flash that blinds him is scored at any stage, passed only with the turn (coach.nadeturn, NadeDrill Turn.cs)."""
from coach import nadeselfflash, nadeturn

SELF = "Car Bottom Flash" + nadeselfflash.SELF


def throw(label=SELF, turned=True, **k):
    tagged = k.pop("turn_away", True)
    return {"label": label, "nade": "flashbang", "landed": True, "self_blind_s": 4.8, "turn_away": tagged,
            "turned_deg": (180 if turned else 3) if tagged else None, "turned": turned if tagged else None} | k


def test_staged_tags_the_label():
    rows = nadeturn.staged("de_dust2", SELF)
    assert len(rows) == nadeturn.THROWS and all(nadeturn.blinds(r) and r["map"] == "de_dust2" for r in rows)
    assert not nadeturn.blinds({"nade": "flashbang", "landed": True, "self_blind_s": 1.9})
    assert not nadeturn.blinds({"nade": "smokegrenade", "landed": True, "self_blind_s": 4.0})
    assert not nadeturn.blinds({"nade": "flashbang", "landed": False, "self_blind_s": 4.0})


def test_tagged_counts_staged_and_the_rows_before():
    face = dict(label="F", self_blind_s=2.1)
    rows = [throw(**face, turn_away=False), throw(**face, turn_away=False), throw(**face, turned=False), {"event": "lap"}]
    assert nadeturn.tagged(rows) == [False, False, True]
    assert nadeturn.tagged([throw()], {SELF: 2}) == [True]


def test_checks():
    good = [throw(), throw(turned=False, passed=False), throw(), throw("X", turn_away=False, nade="hegrenade", self_blind_s=None)]
    assert nadeturn.checks(good)[0][1]
    assert not nadeturn.checks(good[:1])[0][1]                                        # never seen without the turn
    assert not nadeturn.checks([*good, throw(turned=False, passed=True)])[0][1]      # passed without the turn
    assert not nadeturn.checks([*good, throw(turned_deg=40)])[0][1]                   # turned at 40°
    assert not nadeturn.checks([*good, throw("X", turn_away=False, turned=False) | {"turned": False}])[0][1]
    assert not nadeturn.checks([*good, throw("Y", turn_away=True)])[0][1]            # tagged with no blinding before
    assert not nadeturn.checks([throw(turn_away=False)])[0][1]
    assert not nadeturn.checks([])[0][1]
