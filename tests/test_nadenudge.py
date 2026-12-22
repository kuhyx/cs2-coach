"""The same edge twice on a call: the next call a 1 s aim nudge (coach.nadenudge, NadeDrill CallNudge.cs)."""
from coach import nadenudge

TEST = "Mid" + nadenudge.TEST


def row(label="Top Mid", view="call", grade="edge", p=0.4, y=5.5, landed=True, **k):
    return {"label": label, "view": view, "shown": False, "landed": landed, "grade": grade if landed else None,
            "dpitch": p, "dyaw": y, "call_nudge": None, "nudged": False} | k


def test_line_names_his_picture_against_the_book():
    assert nadenudge.line([(0.4, 5.5), (0.4, 5.5)]) == nadenudge.LINE
    assert nadenudge.line([(0.4, -5.5), (0.3, -5.1)]) == "Your call picture is 5.3° RIGHT of the book"
    assert nadenudge.line([(2.0, 0.1), (2.4, 0.3)]) == "Your call picture is 2.2° BELOW the book"
    assert nadenudge.line([(-2.0, 0.1), (-2.4, 0.3)]) == "Your call picture is 2.2° ABOVE the book"
    assert nadenudge.line([(0.4, 5.5)]) is None                    # one edge call
    assert nadenudge.line([(0.4, 5.5), (0.4, 4.4)]) is None        # 1.1° apart: not the same picture
    assert nadenudge.line([(0.2, 0.4), (0.3, 0.5)]) is None        # no fix past 0.5°


def test_top_mid_review_1797770120():
    # his rows: learn, 2 blind, a promoted blind, then 4 calls 90.8-92.4 u off, each "aim 5.5° more RIGHT"
    blind = [row(view="learn", grade="centred", p=0.3, y=0.1, shown=True)] + [row(view="blind", grade="centred", p=0.5, y=0.1)] * 3
    calls = [row(y=5.5), row(y=5.5), row(p=0.3, y=5.4), row(y=5.5)]
    assert nadenudge.expected(blind + calls)[:7] == [None] * 4 + [None, None, nadenudge.LINE]   # the third call: nudged
    calls[2]["call_nudge"] = nadenudge.LINE
    assert nadenudge.expected(blind + calls)[-1] is None   # the rep after the nudge: a plain call
    more = calls + [row(y=5.5), row(y=5.5)]
    assert nadenudge.expected(blind + more)[-1] == nadenudge.LINE   # the same edge twice again


def test_a_centred_call_or_a_miss_clears_it():
    assert nadenudge.expected([row(), row(grade="centred"), row()]) == [None, None, None]
    assert nadenudge.expected([row(), row(landed=False), row(), row()]) == [None, None, None, None]
    assert nadenudge.expected([row(), row(p=None), row(), row()]) == [None, None, None, None]
    assert nadenudge.expected([row(), row(view="blind"), row(), row()]) == [None, None, None, nadenudge.LINE]   # blind reps: no call
    assert nadenudge.expected([row(), row(label="B"), row(), row()]) == [None, None, None, nadenudge.LINE]   # B: its own run
    assert nadenudge.expected([{"event": "lap"}, row(), row(), row()]) == [None, None, nadenudge.LINE]
    assert nadenudge.expected([row()], nadenudge.staged("de_dust2", "Top Mid")) == [nadenudge.LINE]


def test_stage_and_staged():
    copy = nadenudge.stage({"label": "Mid", "stage": "aim", "set": {}, "recall": True, "recall_n": [1, 1], "pos": [1, 2, 3]})
    assert copy == {"label": TEST, "stage": "call", "pos": [1, 2, 3]}
    rows = nadenudge.staged("de_dust2", TEST)
    assert len(rows) == 2 and all(r["map"] == "de_dust2" and r["grade"] == "edge" and nadenudge.call(r) for r in rows)


def test_checks():
    nudge = row(TEST, grade="centred", call_nudge=nadenudge.LINE, nudged=True)
    good = [row("A", view="blind"), nudge, row(), {"event": "lap"}]
    assert nadenudge.checks(good)[0][1]
    assert not nadenudge.checks([])[0][1]
    assert not nadenudge.checks([nudge | {"nudged": False}])[0][1]                # never reached the spot
    assert not nadenudge.checks([row(TEST)])[0][1]                                 # no nudge
    assert not nadenudge.checks([nudge, row(TEST, call_nudge=nadenudge.LINE)])[0][1]   # nudged twice in a row
    assert not nadenudge.checks([nudge, row(), row(), row()])[0][1]               # the third call needed its nudge
    assert not nadenudge.checks([nudge, row(nudged=True)])[0][1]                  # nudged with no nudge
