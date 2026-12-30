"""A lineup left on the edge comes back in every lap (coach.nadeweak, NadeDrill Weak.cs)."""
from coach import nadepromote, nadespare, nadeweak


def edge(label="J", p=-2.0, y=0.5, **k):
    return {"label": label, "landed": True, "grade": "edge", "dpitch": p, "dyaw": y, "edge": "EDGE: aim 9.9° LOWER"} | k


def mid(label="J", **k):
    return {"label": label, "landed": True, "grade": "centred"} | k


def rep(label="J", fix="aim 2.0° LOWER", **k):
    return {"label": label, "landed": True, "weak": True, "weak_fix": fix, "first": True, "retest": False, "promoted": False,
            "passed": False, "shown": False, "level": "retest", "retest_why": "lap", "stage": "aim", "view": "blind"} | k


def test_flagged_on_edge_out_or_three_edges():
    assert nadeweak.runs([edge(), edge(), edge()])["J"].flagged
    assert not nadeweak.runs([edge(), edge(), mid(), edge()])["J"].flagged
    assert nadeweak.runs([mid(), edge(edge_out=True)])["J"].flagged
    assert nadeweak.runs([edge()] * 3 + [mid()])["J"].flagged   # sticky
    assert nadeweak.runs([{"label": "J", "shown": True, "landed": True, "edge_out": True}, {"event": "lap"}, {"label": 3}]) == {}


def test_fix_mean_else_last_edge_text():
    assert nadeweak.runs([edge(p=-1.5), edge(p=-3.5), edge(p=-2.5)])["J"].fix == "aim 2.5° LOWER"
    assert nadeweak.runs([edge(p=-0.2, y=0.1)] * 3)["J"].fix == "EDGE: aim 9.9° LOWER"   # mean under Edge.Min
    assert nadeweak.runs([edge(p=None, edge="EDGE: x")] * 3)["J"].fix == "EDGE: x"
    assert nadeweak.runs([edge(p=None, edge=None)] * 3)["J"].fix is None


def test_healed_after_two_centred_and_the_turn():
    assert nadeweak.runs([edge(edge_out=True), mid(), mid()])["J"].healed
    assert not nadeweak.runs([edge(edge_out=True), mid(), edge(), mid()])["J"].healed
    assert not nadeweak.runs([edge(edge_out=True), mid(), mid(turn_away=True, turned=False)])["J"].healed
    assert nadeweak.runs([edge(edge_out=True), mid(turn_away=True, turned=True), mid()])["J"].healed
    rows = [edge(edge_out=True), mid(), mid(), edge("K", edge_out=True), edge("P", edge_out=True), {"label": "P", "passed": True, "landed": True}]
    assert nadeweak.lapped(rows, {"P"}) == {"J", "K"} and nadeweak.weak(rows, {"P"}) == {"K": "aim 2.0° LOWER"}
    assert nadeweak.flagged(rows) == {"J", "K", "P"}


def test_counted_shape():
    assert nadeweak.counted(rep())
    for bad in ({"weak": False}, {"first": False}, {"retest": True}, {"promoted": True}, {"passed": True}, {"shown": True},
                {"level": "test"}, {"retest_why": "edge"}):
        assert not nadeweak.counted(rep(**bad))


def test_same_fix_within_rounding():
    assert nadeweak._same("aim 2.2° HIGHER", "aim 2.3° HIGHER") and nadeweak._same(None, None)
    assert not nadeweak._same("aim 2.2° HIGHER", "aim 2.2° LOWER") and not nadeweak._same("aim 2.2° HIGHER", "aim 2.5° HIGHER")
    assert not nadeweak._same(None, "aim 2.2° HIGHER")


def test_checks_laps():
    before = [mid("A", passed=True), edge(), edge(), edge()]
    lap = {"event": "lap", "n": 2}
    good = [*before, lap, rep(), mid("A", retest=True, retest_why="lap"), lap, rep()]
    assert nadeweak.checks(good)[0][1]
    assert nadeweak.checks([*before, lap, rep(), lap])[0][1]   # the last lap may end early
    assert not nadeweak.checks([*before, lap, mid("A", retest=True, retest_why="lap"), lap, rep()])[0][1]   # J missing
    assert not nadeweak.checks([*before, lap, rep(fix="aim 4.0° HIGHER"), lap])[0][1]
    assert not nadeweak.checks([*before, lap, rep(first=False), lap])[0][1]
    assert not nadeweak.checks([*before, lap, rep(), rep("A"), lap])[0][1]   # A is not weak
    assert not nadeweak.checks([rep(), *before, lap, rep(), lap])[0][1]   # weak before any lap
    assert not nadeweak.checks([mid("A", passed=True), lap, mid("A", retest=True, retest_why="lap")])[0][1]   # none weak
    assert not nadeweak.checks([rep()])[0][1]


def test_spare_and_promote_checks_take_weak_reps():
    up = rep("A", promoted=True, weak=False, weak_fix=None)
    rows = [mid("A", passed=True, stage="learn"), edge(stage="learn"), edge(stage="learn"), edge(stage="learn"),
            {"event": "lap", "n": 2}, rep(stage="learn"), up, {"event": "lap", "n": 2}, rep(stage="learn"), up | {"stage": "call", "view": "call"}]
    got = dict(nadespare.checks(rows))
    assert all(v for k, v in got.items() if not any(w in k for w in ("turn", "call reps", "refind", "same_aim", "console", "mark")))   # nadeturn, nadenudge, naderefind, nadefocus, nadelandmark: their own tests
    assert nadepromote.checks(rows)[0][1]
