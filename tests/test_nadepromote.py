"""A lineup passed in a session moves up a stage: its lap reps count (coach.nadepromote, NadeDrill Promote.cs)."""
from coach import nadeplan, nadepromote, nadescore, nadespare

LAP = {"event": "lap", "n": 1}


def up(label="A", stage="aim", **k):
    return {"label": label, "landed": True, "first": True, "retest": False, "promoted": True, "shown": False, "passed": False,
            "level": "retest", "retest_why": "lap", "stage": stage, "view": "call" if stage == "call" else "blind"} | k


def test_counted_shape():
    assert nadepromote.counted(up()) and nadepromote.counted(up(stage="call"))
    for bad in ({"view": "call"}, {"retest": True}, {"first": False}, {"passed": True}, {"stage": "learn"}, {"retest_why": None}, {"promoted": False}):
        assert not nadepromote.counted(up(**bad))
    assert not nadepromote.counted(up(stage="call", view="blind"))


def test_checks_aim_then_call():
    before = [{"label": "A", "landed": True, "passed": True, "stage": "learn"}]
    good = [*before, LAP, up(), {"event": "lap", "n": 1}, up(stage="call")]
    assert nadepromote.checks(good)[0][1]
    assert not nadepromote.checks(before)[0][1]                     # no promoted rep
    assert not nadepromote.checks([*before, LAP, up(), LAP, up(stage="call", landed=False), up(stage="call")][:3])[0][1]
    assert not nadepromote.checks([*good, up("B", promoted=False, stage="aim", retest=True, first=False)])[0][1]
    assert not nadepromote.checks([*before, LAP, up(stage="call")])[0][1]   # a call with no aim rep before it
    assert nadepromote.checks([*before, LAP, up(landed=False), LAP, up(stage="call"), up()][:3] and good)[0][1]


def test_spare_checks_take_promoted_laps():
    first = [{"label": "A", "landed": True, "passed": True, "stage": "learn"}, {"event": "lap", "n": 1}, up(), {"event": "lap", "n": 1}, up(stage="call")]
    got = nadespare.checks(first)
    assert got[0][1] and got[-14][1]   # [-13:]: nadelandmark (3), nadeweak, nadeturn, nadenudge, naderefind (4), nadestartoff (3)
    assert not nadespare.checks([first[0], first[1], up(retest_why="x")])[0][1]


def test_stage_reads_promoted_rows_as_counted():
    learn = [{"label": "A", "landed": True, "first": True, "shown": True, "stage": "learn"}] * 2
    assert nadeplan.stage(learn) == ("aim", 0)
    rows = learn + [up(), up(stage="call")]
    assert nadeplan.stage(rows) == ("call", 0)                       # aim landed, then the call landed: call
    assert nadeplan.stage(rows + [up(stage="call")]) == ("call", 1)
    assert nadeplan.stage(rows + [up(stage="call", landed=False)]) == ("aim", nadeplan.AIM_SESSIONS - 1)


def test_score_counts_promoted_reps_as_tests():
    got = nadescore.firsts([up(), up("B", stage="call")], [up(), up("B", stage="call")])
    assert got["tests"] == 2 and got["retests"] is None
