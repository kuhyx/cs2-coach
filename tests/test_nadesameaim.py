"""coach.nadesameaim: the same wrong aim twice (review 1798454969, Window's throws 54 and 59)."""
from coach import naderefind, nadesameaim as n


def row(dpitch, dyaw, landed=False, level="test", label="Window", **kw):
    return {"label": label, "level": level, "view": "blind", "landed": landed, "dpitch": dpitch, "dyaw": dyaw, **kw}


def test_windows_pair():
    rows = [row(-2.9, 7.2, level="blind"), row(-2.2, 7.3)]
    assert n.flags(rows) == [False, True]
    assert naderefind.side(rows[1]) == 1   # 2.2° of height: armed by SIDE alone now too
    assert naderefind.armed([*rows, row(0, 0, True)]) == [0, 0, 1]


def test_height_only_arms_too():
    rows = [row(5.0, -0.4), row(5.5, -0.2), row(0, 0, True)]
    assert n.flags(rows) == [False, True, False] and naderefind.armed(rows)[2] == -1
    assert naderefind.armed([row(5, 0), row(5, 0), row(0, 0, True)])[2] == 1
    assert naderefind.evidence([*rows[:2], row(0.1, 0.2, True)])["refind"]["without"]["n"] == 1


def test_not_the_same_wrong_aim():
    first = row(0, 7)
    for second in (row(0, 8.2), row(1.2, 7), row(0, 7, label="B"), row(0, 7, how="stuck"), row(0, 7, shown=True),
                   row(0, 7, wrong_lineup="B"), row(None, None), row(0, 7, aim_ref="own")):
        assert n.flags([first, second]) == [False, False], second
    assert n.flags([row(0.5, 2), row(0.5, 2)]) == [False, False]   # under 3° off: not a wrong aim
    assert n.flags([first, row(0, 0, True), first]) == [False, False, False]   # landed since
