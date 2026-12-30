"""coach.naderefind: the next blind test after a sideways miss, with and without a refind (review 1798457114)."""
from coach import nadeselfflash, nadestaged, nadenudge
from coach import naderefind as n


def row(level="test", dyaw=0.0, landed=False, dpitch=0.5, label="Moto", **kw):
    view = "blind" if level in n.LEVELS else level
    return {"map": "de_inferno", "label": label, "level": level, "view": view, "landed": landed, "dpitch": dpitch, "dyaw": dyaw, **kw}


def test_side_of_todays_misses():
    assert [n.side(row(dyaw=d, dpitch=p)) for p, d in ((0.8, 3.6), (1.2, 5.6))] == [1, 1]   # Moto: "more RIGHT"
    assert n.side(row(dyaw=-6.7, dpitch=0.6)) == -1 and n.side(row("retest", -9.6, dpitch=1.6)) == -1   # Garden: "more LEFT"
    assert n.side(row(dyaw=3.0)) == 1
    for r in (row(dyaw=2.9), row(dyaw=5, dpitch=3.0), row(dyaw=5, landed=True), row("blind", 5), row(dyaw=5, how="stuck"),
              row(dyaw=5, shown=True), row(dyaw=5, rush=True), row(dyaw=None)):
        assert n.side(r) == 0


def test_evidence_with_and_without():
    rows = [row(dyaw=3.6), row("fade", 0.1, True, refind=False, refind_due=True), row(dyaw=5.6), row("fade", 0.1, True, refind=True, refind_due=True),
            row(label="Garden", dyaw=-6.7), row(dyaw=-0.4, landed=True), row(label="Garden", dyaw=0.9, landed=True), "x"]
    got = n.evidence(rows)["refind"]
    assert got["with"] == {"n": 1, "before": 5.6, "after": 0.4, "landed": 1}
    assert got["without"] == {"n": 2, "before": 5.2, "after": 3.2, "landed": 1}
    assert got["thrown_before_the_fade"] == 1 and len(got["tests"]) == 3


def test_nothing_to_compare():
    assert n.evidence([row(dyaw=-9.6)])["refind"]["with"] == {"n": 0, "before": None, "after": None, "landed": 0}


FIRST = {"label": "Mid", "stage": "learn", "set": {}, "recall": True, "recall_n": [1, 1], "pos": [1, 2, 3]}


def test_staged_copies_are_armed():
    left, right = n.stage([FIRST, {"label": "B"}])
    assert left == {"label": "Mid" + n.LEFT, "stage": "aim", "pos": [1, 2, 3]} and right["label"] == "Mid" + n.RIGHT
    rows = n.staged("de_dust2", [FIRST])
    assert [r["landed"] for r in rows] == [True, False, False, True, False] and [n.side(r) for r in rows] == [0, 1, 1, 0, -1]
    assert n.stage([]) == n.staged("de_dust2", []) == []


def test_nadestaged_rows_by_label():
    spots = [{"label": "A" + nadeselfflash.SELF}, {"label": "B"}, {"label": "C" + nadenudge.TEST}]
    got = nadestaged.rows("de_dust2", spots)
    assert [r["label"] for r in got] == [spots[0]["label"]] * (len(got) - 2) + [spots[2]["label"]] * 2 and len(got) > 2


def test_armed_until_a_blind_throw_lands():
    rows = [row(dyaw=5.6), row("fade", landed=True), row("blind", 20.0), row("test", 9, dpitch=4), row(dyaw=-4.0), row(landed=True), row("fade")]
    assert n.armed(rows) == [0, 1, 1, 1, 0, -1, 0]
    assert n.armed(rows[1:2], rows[:1]) == [1]


def ladder(end, off, **last):
    base = {"label": "Mid" + end, "same_aim": False, "refind": False, "refind_due": False, "refind_off": None, "refind_sent": None,
            "refind_body": None, "drift": None, "placed": {"sets": 1}, "hud_lines": 1}
    return [row("blind", 20.0, dpitch=0.0, **base | {"same_aim": end == n.LEFT}), *[row("hints", 0, True, **base)] * 2, row("fade", 0, True, **base),
            row("fade", 0, True, **base | {"refind": True, "refind_due": True, "refind_off": [0.1, off],
                                             "refind_sent": [0.1, off], "refind_body": 0.0} | last)]


def test_checks():
    early = {"event": "refind_early", "label": "Mid" + n.LEFT, "after_s": 0.3}
    ok = lambda rows: [v for _, v in n.checks(rows)]
    right = ladder(n.RIGHT, -30.0)
    assert ok([*ladder(n.LEFT, 30.0), early, *right]) == [True] * 5
    assert ok([]) == [False] * 5
    for bad in (dict(drift=[0, 30]), dict(hud_lines=2), dict(refind=False), dict(refind_off=None), dict(refind_off=[0, -30.0]),
                dict(refind_sent=None), dict(refind_sent=[0.1, 0.0]), dict(refind_sent=[-40.0, 30.0]),   # not sent, not turned, not his height
                dict(refind_body=None), dict(refind_body=-41.5), dict(placed={"sets": 2}), dict(placed=None)):
        assert ok([*ladder(n.LEFT, 30.0, **bad), early, *right]) == [False, True, True, True, True], bad
    other = row("fade", label="B", refind=True, refind_due=True)
    assert ok([*ladder(n.LEFT, 30.0), early, *right, other]) == [True, False, True, True, True]
    assert ok([*ladder(n.LEFT, 30.0), early | {"after_s": 0.5}, *right]) == [True, True, False, True, True]
    fault = {"event": "view_fault", "label": "Mid" + n.RIGHT}
    assert ok([*ladder(n.LEFT, 30.0), early, fault, *right]) == [True, True, True, True, False]
