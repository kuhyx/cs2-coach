from coach import drillframes, strafetoward, strafewide as W


def rep(side, moving, **kw):
    return {"result": "won", "moving": moving, "wide": True, "wide_side": side, "toward": side == "toward", "off_rep": "placed", **kw}


ROWS = [rep("toward", False), rep("away", True), rep("away", False), rep("away", None)]
SAYS = "enemy 20 to 45 degrees off the crosshair: 1 of 3 first shots moving (0 of 1 toward your strafe, 1 of 2 away from it)"


def test_line_and_review():
    old = [{"result": "won", "moving": True, "toward": True, "wide": None}]
    assert W.line(ROWS + old) == SAYS and W.line(ROWS[1:]) == "" == W.line(old)
    rec = {"drill": "strafe", "rows": ROWS}
    assert drillframes.brief(rec)["strafe_wide"] == SAYS
    assert strafetoward.facts([{**rec, "date": "d"}]) == [f"d: {SAYS}"]


def test_wide_reps_stay_out_of_the_toward_share():
    s = strafetoward.score(ROWS)
    assert s["toward_shots"] == s["other_shots"] == 0


def test_checks():
    good = rep("away", False, seen_off_deg=33.0, shot_off_deg=2.0)
    assert W.checks([good])[0][1]
    assert not W.checks([{**good, "wide_side": None}])[0][1] and not W.checks([{**good, "seen_off_deg": 9.0}])[0][1]
    assert strafetoward.checks([good])[1][1] and not strafetoward.checks([good])[0][1]
