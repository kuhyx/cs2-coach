from coach import nadeaim, nadeclean as C, nadedrill as nd


def row(level, grade, *, spot=4, first=False, **kw):
    landed = grade is not None
    return {"session": "s1", "spot": spot, "label": f"spot {spot}", "level": level, "first": first, "landed": landed,
            "grade": grade, "result": "landed" if landed else "missed", "dist": 89.4 if grade == "edge" else 20.0} | kw


def visit():
    """Review 1797577730's spot 4 under the rule: 89.4 and 82.6 u off a 90 u ring, then a centred one."""
    return [row("blind", "edge", first=True), row("blind", "edge"), row("blind", "centred", passed=True),
            row("blind", None, spot=5, first=True), row("hints", "edge", spot=5), row("hints", "edge", spot=5),
            row("fade", "edge", spot=5), row("fade", "edge", spot=5), row("test", "edge", spot=5),
            row("test", "edge", spot=5, shown=True), row("test", "edge", spot=5), row("test", "centred", spot=5, passed=True),
            row("retest", "edge", spot=4, retest=True), row("blind", "edge", spot=4, first=True, passed=False),
            row("blind", "edge", spot=4, first=True),
            row("blind", "edge", spot=6, first=True), row("blind", "edge", spot=6), row("blind", "edge", spot=6),
            row("retest", "edge", spot=6, retest=True, retest_why="edge", view="blind")]


def test_held_only_a_second_edge_land_in_a_row_at_blind_or_test():
    assert C.held(visit()) == [False, True, False, False, False, False, False, False, False, False, True, False,
                               False, False, False, False, True, True, False]
    assert C.runs(visit()) == [1, 2, 0, 0, 0, 0, 0, 0, 1, 0, 2, 0, 0, 1, 1, 1, 2, 3, 0]
    assert C.moved(visit()) == [False] * 17 + [True, False]


def test_checks_pass_on_the_plugin_rows_and_fail_on_a_lie():
    rows = visit()
    for r, w, g in zip(rows, C.held(rows), C.moved(rows)):
        r["edge_held"], r["edge_out"] = w, g
    assert [ok for _, ok in C.checks(rows)] == [True, True]
    assert nadeaim.checks(rows)[-8:-6] == C.checks(rows)
    rows[1]["passed"] = True   # two edge lands passed it
    assert not C.checks(rows)[0][1]
    rows[1]["passed"], rows[2]["edge_held"] = False, True
    assert not C.checks(rows)[0][1]
    assert not C.checks([r for r in rows if not r.get("passed")])[0][1]
    rows[1]["passed"] = False
    rows[-1]["retest_why"] = "landed_with_marks"   # the moved spot came back with another why
    assert not C.checks(rows)[1][1]
    rows[-1]["retest_why"], rows[-2]["edge_out"] = "edge", False
    assert not C.checks(rows)[1][1]
    assert not C.checks(rows[:-1])[1][1]


def test_score_gives_clean_of_5_next_to_the_gate():
    reps = [row("blind", g, first=True, spot=i, stage="aim", t=i) for i, g in enumerate(["edge", "edge", "centred", None, "edge"])]
    g = nd.score(reps)
    assert (g["landed_of_5"], g["clean_of_5"]) == (4, 1)
    assert nd.score([])["clean_of_5"] is None


def test_no_third_edge_land_fails_the_self_test():
    rows = [row("blind", "centred", first=True), row("blind", "edge", passed=True)]
    assert not C.checks(rows)[1][1]
