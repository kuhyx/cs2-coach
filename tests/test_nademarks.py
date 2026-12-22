from coach import nademarks, nadetries

HE = {"label": nademarks.SPOT + " (stand still, left click)", "nade": "hegrenade", "stage": "aim"}


def _row(label="a", at=200.0):
    return {"label": label, "aim_at": at}


def _wall(at=16.0):
    return _row("x" + nademarks.WALL, at)


def test_stage_is_the_window_he_at_learn_and_capped():
    out = nademarks.stage([{"label": "b", "nade": "smokegrenade"}, HE])
    assert [(s["label"], s["stage"]) for s in out] == [(HE["label"] + nademarks.WALL, "learn")]
    assert nadetries.cap(out)[0]["tries"] == 2
    assert nademarks.stage([]) == []


def test_the_cross_short_of_the_wall_and_full_in_the_open():
    assert nademarks.checks([_row(), _wall(), _wall()])[0][1]


def test_a_cross_behind_the_wall_or_clipped_everywhere_fails():
    for rows in ([_wall(200.0), _row()], [_wall(None), _row()], [_wall(), _row(at=16.0)], [_row()]):
        assert not nademarks.checks(rows)[0][1]
