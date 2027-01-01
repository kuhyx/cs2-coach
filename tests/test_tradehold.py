from coach import tradedrill, tradehold


def rep(**kw):
    return {"result": "lost", "secs": 2.1, "hold_u": 24.0, "killer_drift_u": 20.0, "killer_pulls": 0, "pull_u": 0.0} | kw


def test_held():
    assert tradehold.held(rep())
    assert tradehold.held(rep(killer_drift_u=40.0, killer_pulls=3))
    assert not tradehold.held(rep(killer_drift_u=447.0, killer_pulls=0))  # the Underpass walk, 2026-12-19
    assert not tradehold.held(rep(killer_drift_u=None))
    assert not tradehold.held(rep(killer_drift_u=True))
    assert not tradehold.held(rep(hold_u=None))
    assert not tradehold.held(rep(killer_pulls=None))
    assert tradehold.held({"secs": None, "killer_drift_u": None})
    assert not tradehold.held({"secs": None, "killer_drift_u": 3.0})
    for free in ({"los_from_start": False, "swing_u": None}, {"swing_u": 300, "learned_blocked": True}):
        assert tradehold.held(rep(**free, killer_drift_u=210.0))  # not held, but measured
        assert not tradehold.held(rep(**free, killer_drift_u=None))
        assert not tradehold.held(rep(**free, killer_pulls=1))


def test_rows_before_the_rename():
    old = {"secs": 2.1, "hold_u": 48.0, "killer_off": 30.0, "killer_pulls": 0}
    assert tradehold.held(old)
    assert tradehold.hold_score([old])["killer_drift_max"] == 30.0


def test_hold_score():
    none = {"killer_drift_max": None, "killer_free_drift_max": None, "killer_pulled_reps": None}
    assert tradehold.hold_score([{"result": "lost"}]) == none
    rs = [rep(killer_drift_u=20.0), rep(killer_drift_u=39.5, killer_pulls=4), {"result": "x", "killer_drift_u": None}]
    rs.append(rep(los_from_start=False, swing_u=None, killer_drift_u=210.0))
    assert tradehold.hold_score(rs) == {"killer_drift_max": 39.5, "killer_free_drift_max": 210.0, "killer_pulled_reps": 1}


def test_checks():
    held, edge, free = tradehold.CHECK, tradehold.PULL_CHECK, tradehold.FREE_CHECK
    blocked = rep(learned_blocked=True, killer_drift_u=27.0)
    pulled = rep(killer_drift_u=27.0, killer_pulls=1, pull_u=3.0)
    assert tradehold.checks([]) == [(held, False), (edge, False), (free, False)]
    assert tradehold.checks([rep(), pulled, blocked]) == [(held, True), (edge, True), (free, True)]
    assert tradehold.checks([rep(), pulled, rep(killer_drift_u=210.0)]) == [(held, False), (edge, True), (free, False)]


def test_a_pull_stops_him_at_the_edge():
    pulled = rep(killer_drift_u=27.0, killer_pulls=1, pull_u=4.0)
    assert tradehold.edged([pulled, rep(), {"result": "x", "killer_drift_u": None, "pull_u": None}])
    assert not tradehold.edged([rep()])  # none pulled: the change never ran
    assert not tradehold.edged([pulled, rep(pull_u=27.0)])  # back onto the spot: a 27 u jump
    assert not tradehold.edged([pulled, rep(pull_u=None)])


def test_wired_into_the_drill():
    assert "killer_drift_u" in tradedrill.TEST_FIELDS
    names = [n for n, _ in tradedrill.test_checks([rep()])]
    assert {tradehold.CHECK, tradehold.PULL_CHECK, tradehold.FREE_CHECK} <= set(names)
    assert "killer_drift_max" in tradedrill.score([rep()])
