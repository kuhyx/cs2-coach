from pathlib import Path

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
    good = rep("away", False, seen_off_deg=33.0, shot_off_deg=2.0, off_band="30-45")
    usual = {"off_rep": "placed", "off_band": "8-20", "wide": None}
    ok = lambda *rs: W.checks(list(rs))[0][1]
    assert ok(good) and ok(good, usual, {"off_rep": "no_place", "off_band": None}) and not ok(usual) and not ok()
    assert not ok({**good, "wide_side": None}) and not ok({**good, "seen_off_deg": 9.0})
    assert ok({**good, "off_band": "20-30"}) and not ok({**good, "seen_off_deg": 40.0, "off_band": "20-30"})  # not seen in its band
    # every placed rep has the band it was drawn from
    assert not ok(good, {**usual, "off_band": None}) and not ok(good, {**usual, "off_band": "20-30"}) and not ok({**good, "off_band": "8-20"})
    assert strafetoward.checks([good])[1][1] and not strafetoward.checks([good])[0][1]


def shots(band, n, moving, **kw):
    return [{"result": "won", "off_rep": "placed", "wide": band != "8-20" or None, "off_band": band, "moving": i < moving, **kw} for i in range(n)]


def session(day, *rows, drill="strafe"):
    return {"drill": drill, "date": f"d{day}", "started": day, "rows": [r for rs in rows for r in rs]}


HALF = [shots("8-20", 6, 0), shots("20-30", 4, 2), shots("30-45", 4, 1)]
BANDS = ("moving first shots by how far off the crosshair the enemy came, over 2 session(s): 8 to 20 degrees 0 of 12 (0 %), "
         "20 to 30 degrees 4 of 8 (50 %), 30 to 45 degrees 2 of 8 (25 %)")


def test_bands_add_up_the_sessions():
    a, b = session(1, *HALF), session(2, *HALF)
    assert W.bands([a, {"drill": "strafe"}, session(3, *HALF, drill="flow"), b]) == BANDS
    assert W.bands([a]) == "" == W.bands([])  # 4 shots in a wide band say nothing
    assert W.bands([a, session(2, HALF[0], HALF[1], shots("30-45", 3, 3))]) == ""  # one band is short: no comparison
    assert W.bands([a, session(2, *HALF[:2], [{**r, "moving": None} for r in HALF[2]])]) == ""  # no first shot
    assert "over 8 session(s)" in W.bands([session(i, *HALF) for i in range(12)])  # not his first weeks for ever


def test_older_rows():
    """Before the band: a placed rep that is not wide was drawn from 8 to 20 degrees; a wide one could be either."""
    assert W.band({"off_rep": "placed"}) == "8-20"
    assert [W.band(r) for r in ({"off_rep": "placed", "wide": True}, {"off_rep": "no_place"}, {})] == [None] * 3


def test_bands_reach_both_reviews():
    a, b, c = (session(i, *HALF) for i in (1, 2, 3))
    assert W.brief(b, [a, b, c]) == {"strafe_bands": BANDS}  # a late review never reads the session after it
    assert W.brief(a, [a, b, c]) == {} == W.brief({**b, "drill": "peeks"}, [a, b, c])
    assert strafetoward.facts([a, b])[-1] == BANDS
    src = (Path(W.__file__).parent / "sessionreview.py").read_text()
    assert "strafewide.brief(rec, past)" in src


def test_the_plugin_draws_half_of_them_from_20_to_30():
    src = (Path(W.__file__).parent.parent / "plugins" / "StrafeDrill" / "StrafeDrill.Wide.cs").read_text()
    assert "WideMinDeg = 20f, WideMidDeg = 30f, WideMaxDeg = 45f;" in src
    assert "_testWides : _rng.Next(2)) % 2 != 0;" in src
    assert "foreach (var (f, w) in new[] { (far, way), (far, -way), (!far, way), (!far, -way) })" in src  # the drawn band first
