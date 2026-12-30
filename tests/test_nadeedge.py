from coach import nadeaim, nadeedge as E, nadereview, nadescore

RUSH, CAR = "T B Rush", "CT A Car Bottom"


def row(label, result, dist, aim, **kw):
    r = {"session": "s1", "label": label, "spot": 1, "nade": "flashbang", "result": result,
         "landed": result == "landed", "dist": dist, "dpitch": aim[0] if aim else None, "dyaw": aim[1] if aim else None}
    return r | kw


def test_centred_caps_a_flash_ring():
    assert E.centred(30.9, "flashbang") and not E.centred(68.6, "flashbang")   # 0.5 x 250 would be 125
    assert E.centred(44.9, "smokegrenade") and not E.centred(45.0, "smokegrenade")


def test_fix_names_the_bigger_error():
    assert E.fix((1.9, 3.1)) == "aim 3.1° more RIGHT"   # T B Rush, review 1797758181
    assert E.fix((-1.2, 0.4)) == "aim 1.2° LOWER"
    assert E.fix((0.7, -0.2)) == "aim 0.7° HIGHER"
    assert E.fix((0.1, -2.5)) == "aim 2.5° more LEFT"
    assert E.fix((0.5, 0.0)) is None


def test_near_miss_points_away_from_the_miss():
    assert E.near_miss([], (0.0, 0.0)) is None
    misses = [(-1.1, 2.8), (-1.2, 2.8), (9.0, 9.0)]
    assert E.near_miss(misses, (-0.9, 2.8)) == "EDGE: 0.2° from a miss, aim 0.5° LOWER"   # Car Bottom
    assert E.near_miss(misses, (-0.4, 2.7)) is None
    assert E.near_miss([(1.0, 0.0)], (1.0, 0.0)) == "EDGE: 0.0° from a miss"
    assert E.near_miss([(-1.0, 0.0)], (-0.6, 0.0)) == "EDGE: 0.4° from a miss, aim 0.5° LOWER"
    assert E.near_miss([(0.0, 0.0)], (-0.3, 0.0)) == "EDGE: 0.3° from a miss, aim 0.5° HIGHER"
    assert E.near_miss([(0.0, 0.0)], (0.1, 0.3)) == "EDGE: 0.3° from a miss, aim 0.5° more LEFT"
    assert E.near_miss([(0.0, 0.0)], (0.0, -0.5)) == "EDGE: 0.5° from a miss, aim 0.5° more RIGHT"


def session():
    return [row(RUSH, "landed", 68.6, (2.1, 3.1)), row(RUSH, "landed", 28.3, (2.0, 0.3)),
            row(CAR, "landed", 9.5, (0.4, 2.7)), row(CAR, "missed", 291.9, (-1.1, 2.8)),
            row(CAR, "landed", 12.4, (-0.9, 2.7)), row(CAR, "landed", 70.0, (-0.8, 2.8), retest=True, level="retest"),
            row(CAR, "missed", None, None, how="stuck"), row(CAR, "wrong_lineup", 900.0, (-0.9, 2.7)),
            row(RUSH, "landed", 30.0, None)]


def test_expected_grades_and_lines():
    assert E.expected(session()) == [
        ("edge", "aim 3.1° more RIGHT"), ("centred", None), ("centred", None), (None, None),
        ("centred", "EDGE: 0.2° from a miss, aim 0.5° LOWER"), ("edge", "EDGE: 0.3° from a miss, aim 0.5° LOWER"),
        (None, None), (None, None), ("centred", None)]


def test_checks_pass_on_the_plugin_rows_and_fail_on_a_lie():
    jumped = row("CT", "missed", 816.0, (-0.3, 0.0), why="released 31 ms before the jump (up 151 u/s, the lineup's 280)")
    rows = [*session(), jumped, row("CT", "landed", 2.0, (-0.3, 0.0))]
    for r, (g, e) in zip(rows, E.expected(rows)):
        r["grade"], r["edge"] = g, e
    assert all(ok for _, ok in E.checks(rows))
    assert all(ok for _, ok in nadeaim.checks(rows)[-7:-4])
    assert not E.checks(session())[1][1]   # no centred landing after a jumped miss: not shown
    rows[0]["edge"] = None
    assert not E.checks(rows)[0][1]
    assert not E.checks([r for r in rows if not r.get("retest")])[2][1]


def test_retests_count_centred_only():
    rt = {"retest": True, "level": "retest", "landed": True}
    assert nadescore.retests([rt | {"grade": "edge"}, rt | {"grade": "centred"}, rt, rt | {"landed": False}]) == "2/4"
    assert nadescore.clean(rt) and not nadescore.clean(rt | {"grade": "edge"})


def test_lineups_for_the_review():
    rows = session()
    for r, (g, e) in zip(rows, E.expected(rows)):
        r["grade"], r["edge"] = g, e
    got = E.lineups(rows)
    assert got == {RUSH: {"centred": 2, "edge": 1, "near_miss": 0, "gap": None},
                   CAR: {"centred": 2, "edge": 1, "near_miss": 2, "gap": 0.2}}
    assert nadereview.throws(rows)["landings"] == got
    assert E.lineups([row(CAR, "missed", 291.9, (-1.1, 2.8))]) == {}


def test_a_jumped_or_wrong_click_miss_makes_no_edge():
    at = {"session": 1, "label": "CT", "dpitch": -0.3, "dyaw": 0.0}
    land = at | {"result": "landed", "landed": True, "dist": 2.0, "nade": "smokegrenade"}
    for why in ("released 31 ms before the jump (up 151 u/s, the lineup's 280)", "released 31 ms before the jump",
                "JUMPTHROW: you didn't jump (up 0 u/s), aim 2° HIGHER", "STAND-STILL lineup: you jumped (up 139 u/s)",
                "up 260 u/s, your landed 126-211", "right click, the lineup: left click"):
        rows = [at | {"result": "missed", "landed": False, "why": why}, land]
        assert E.expected(rows, test=False)[1] == ("centred", None), why
        assert E.lineups(rows)["CT"]["gap"] is None
        assert E.after_technique([rows[0], land | {"grade": "centred"}])
    aimed = [at | {"result": "missed", "landed": False, "why": "STOOD 20 u AHEAD of the spot ring"}, land]
    assert E.expected(aimed, test=False)[1] == ("centred", "EDGE: 0.0° from a miss")
    assert not E.after_technique([aimed[0], land | {"grade": "centred"}, at | {"rush": True}])
