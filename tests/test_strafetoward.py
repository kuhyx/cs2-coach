from coach import drillframes, review, strafeseed, strafetoward as T


def rep(toward, moving, **kw):
    return {"result": "won", "moving": moving, "toward": toward, **kw}


ROWS = [rep(True, i < 3) for i in range(5)] + [rep(False, i < 1) for i in range(5)]
SAYS = "enemy on the side you strafe toward: 60 % of first shots moving (5), else 20 % (5)"


def test_line_and_score():
    extra = [rep(None, True), rep(True, True, kind="tap"), rep(False, True, kind="w"), rep(True, None),
             {"result": "won", "moving": True}]
    assert T.line(ROWS + extra) == SAYS
    assert T.line(ROWS[1:]) == ""
    old = strafeseed.score([{"result": "won", "moving": False, "stop": "counter", "t": 1}])
    assert old["toward_shots"] == 0 and old["toward_moving_pct"] is None


def test_review_texts():
    rec = {"drill": "strafe", "rows": ROWS}
    assert drillframes.brief(rec)["strafe_toward"] == SAYS
    assert T.brief({"drill": "peeks", "rows": ROWS}) == {} == T.brief({"drill": "strafe"})
    facts, _ = review.drill({"id": "strafe", "name": "Strafe"}, [rec], [])
    assert any(f.endswith(SAYS) for f in facts)


def test_checks():
    good = rep(True, False, off_rep="placed", seen_off_deg=12.0, shot_off_deg=3.0)
    assert T.checks([good])[0][1]
    assert not T.checks([good, {**good, "seed": [1, 2, 3]}])[0][1]
    assert not T.checks(ROWS)[0][1]
