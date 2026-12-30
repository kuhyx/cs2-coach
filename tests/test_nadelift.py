"""coach.nadelift: a landed throw ends "target suspect" for the rest of the session."""
from __future__ import annotations

import json

from coach import nadedrill, nadefresh, nadelift, nadeplan, serverdrills


def row(dist: float, **kw) -> dict:
    return {"session": "a", "label": "Tetris", "map": "de_mirage", "suspect": True, "dist": dist,
            "landed": dist <= 90, "stage": "learn"} | kw


def test_lifts() -> None:
    assert nadelift.lifts(row(3.9))
    assert nadelift.lifts(row(44.5, suspect_cleared=True))
    assert not nadelift.lifts(row(44.5))
    assert not nadelift.lifts(row(3.9, landed=False))
    assert not nadelift.lifts(row(3.9) | {"dist": None})


def test_lift_from_the_lifting_throw_on_per_session_and_lineup() -> None:
    rows = [row(44.5), row(3.9), row(99.9), row(2.0, label="Window", landed=False), row(50, session="b")]
    assert [r["suspect"] for r in nadelift.lift(rows)] == [True, False, False, True, True]
    assert rows[1]["suspect"] is True   # not changed in place
    assert nadelift.lift([row(1.0, suspect=False)])[0]["suspect"] is False


def test_stage_and_plan_count_the_cleared_rows(tmp_path, monkeypatch) -> None:
    rows = [row(3.9), row(2.3)]
    (tmp_path / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    monkeypatch.setattr(serverdrills, "folder", lambda _drill: tmp_path)
    assert nadeplan.stage(rows) == ("learn", 0)
    assert nadeplan.stage(nadeplan.past_rows("de_mirage")) == ("aim", 0)


def test_score_counts_a_later_first_throw() -> None:
    rows = [row(3.9, first=False), row(2.0, label="Tetris", first=True, stage="aim")]
    assert nadefresh.score(rows) == nadedrill.score(nadelift.lift(rows))
    assert nadefresh.score(rows) != nadedrill.score(rows)


def test_staged_copy() -> None:
    (s,) = nadelift.stage([{"label": "L", "set": {}, "recall": 1, "recall_n": 2, "stage": "aim"}, {"label": "M"}])
    assert s == {"label": "L" + nadelift.TEST, "stage": "learn", "target_suspect": True}
    assert nadelift.stage([]) == []


def test_checks() -> None:
    ours = "L" + nadelift.TEST
    rows = [{"label": ours, "landed": True, "suspect_cleared": True, "suspect": False},
            {"label": ours, "suspect_cleared": False, "suspect": False, "passed": True},
            {"label": ours, "suspect_cleared": False, "suspect": False, "first": True, "promoted": True},
            {"label": "M", "suspect_cleared": False, "suspect": True}, {"event": "complete"}]
    assert [ok for _, ok in nadelift.checks(rows)] == [True, True]
    assert [ok for _, ok in nadelift.checks([*rows[1:], {"label": "M", "suspect": True}])] == [False, False]
