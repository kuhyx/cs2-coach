from coach import tradedrill, tradehold


def rep(**kw):
    return {"result": "lost", "secs": 2.1, "hold_u": 48.0, "killer_off": 30.0, "killer_pulls": 0} | kw


def test_held():
    assert tradehold.held(rep())
    assert tradehold.held(rep(killer_off=60.0, killer_pulls=3))
    assert not tradehold.held(rep(killer_off=447.0, killer_pulls=0))  # the Underpass walk, 2026-12-19
    assert not tradehold.held(rep(killer_off=None))
    assert not tradehold.held(rep(killer_off=True))
    assert not tradehold.held(rep(hold_u=None))
    assert not tradehold.held(rep(killer_pulls=None))
    assert tradehold.held({"secs": None, "killer_off": None})
    assert not tradehold.held({"secs": None, "killer_off": 3.0})
    assert tradehold.held(rep(los_from_start=False, swing_u=None, killer_off=None))  # no sight: not held


def test_hold_score():
    assert tradehold.hold_score([{"result": "lost"}]) == {"killer_off_max": None, "killer_pulled_reps": None}
    rs = [rep(killer_off=20.0), rep(killer_off=55.5, killer_pulls=4), {"result": "x", "killer_off": None}]
    assert tradehold.hold_score(rs) == {"killer_off_max": 55.5, "killer_pulled_reps": 1}


def test_checks():
    assert tradehold.checks([]) == [(tradehold.CHECK, False)]
    assert tradehold.checks([rep(), rep(killer_off=63.0, killer_pulls=1)]) == [(tradehold.CHECK, True)]
    assert tradehold.checks([rep(), rep(killer_off=210.0)]) == [(tradehold.CHECK, False)]


def test_wired_into_the_drill():
    assert "killer_off" in tradedrill.TEST_FIELDS
    names = [n for n, _ in tradedrill.test_checks([rep()])]
    assert tradehold.CHECK in names
    assert "killer_off_max" in tradedrill.score([rep()])
