"""coach.plan: a plan's items join the review ideas, worked off by the one board task (kuhy, 2026-12-19: "can you
make tdo implemetner implement its ideas automatically same way as it does with improvmetns over dreill revie")."""
from __future__ import annotations

import importlib
import json
from pathlib import Path

import pytest

from coach import ideas as I
from coach import lanes, paths
from coach import plan as P
from coach import sessionreview as S


def item(title: str, drill: str | None = "review", **kw: str) -> dict:
    return {"drill": drill, "title": title, "why": "w", "change": "c"} | kw


def write(tmp_path: Path, raw: object, name: str = "plan.json") -> Path:
    f = tmp_path / name
    f.write_text(json.dumps(raw))
    return f


def test_plans_live_in_his_checkout() -> None:
    fresh = importlib.reload(P)  # conftest points PLANS at a temp folder; its teardown puts that back
    assert fresh.LANE == "review" and fresh.PLANS == paths.main_root() / "data" / "plans"


def test_load_changes_and_stamp(tmp_path: Path) -> None:
    assert P.load() == [] and P.changes() == []  # no plans folder yet
    P.PLANS.mkdir(parents=True)
    (P.PLANS / "1.json").write_text(json.dumps({"id": "1", "drill_changes": [item("a") | {"id": "1-0"}, "x"]}))
    (P.PLANS / "2.json").write_text("not json")
    (P.PLANS / "3.json").write_text("[]")  # not a plan
    (P.PLANS / "4.json").write_text(json.dumps({"id": "4"}))
    assert [p["id"] for p in P.load()] == ["1", "4"]
    assert [c["id"] for c in P.changes()] == ["1-0"]
    assert int(P.stamp([])) > 1797000000000
    assert P.stamp([{"id": "9999999999999"}, {"id": "x"}, {}]) == "10000000000000"


def test_items_of_a_plan_file() -> None:
    assert P.items({"drill_changes": [item(" t ", None), item("", change="c"), item("t2", change=""), 3]}) == [
        {"drill": "review", "title": "t", "why": "w", "change": "c"}]
    assert P.items([item("t", "strafe", why=None)]) == [{"drill": "strafe", "title": "t", "why": "", "change": "c"}]
    assert P.items({"drill_changes": "no"}) == [] and P.items(5) == []


def test_add_dedupes_and_joins_the_ideas(tmp_path: Path) -> None:
    S.REVIEWS.mkdir(parents=True)
    (S.REVIEWS / "5.json").write_text(json.dumps({"id": "5", "review": {"drill_changes": [
        {"id": "5-0", "drill": "strafe", "title": "judge the whole burst", "change": "c", "why": "w"}]}}))
    f = write(tmp_path, {"source": "reports/review-plan.md", "drill_changes": [
        item("Judge the whole burst please", "strafe"),  # an earlier idea: dropped
        item("Weekly flag budget"), item("Weekly flag budget!"),  # a repeat of the one before: dropped
        item("Rename the draw")]})
    p = P.add(f)
    assert p["source"] == "reports/review-plan.md" and len(p["made"]) == 16
    assert [(c["id"], c["drill"], c["title"]) for c in p["drill_changes"]] == [
        (f"{p['id']}-0", "review", "Weekly flag budget"), (f"{p['id']}-1", "review", "Rename the draw")]
    assert json.loads((P.PLANS / f"{p['id']}.json").read_text()) == p
    todo = I.left(S.load(), S._done())  # after the reviews' ideas, worked off like them
    assert [c["id"] for c in todo] == ["5-0", f"{p['id']}-0", f"{p['id']}-1"]
    assert lanes.lanes(todo) == {"strafe": ["5-0"], "review": [f"{p['id']}-0", f"{p['id']}-1"]}
    assert f"## [{p['id']}-1] review: Rename the draw" in I.listing(todo)
    again = P.add(f)  # the same file again: every item is an earlier idea now
    assert again["drill_changes"] == [] and len(P.load()) == 1
    assert P.add(write(tmp_path, [item("A new one")], "bare.json"))["source"].endswith("bare.json")
    with pytest.raises(ValueError):
        P.add(write(tmp_path, {"drill_changes": []}, "empty.json"))


def test_main(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    assert P.main([]) == 2 and P.main(["list", "x"]) == 2
    assert "usage" in capsys.readouterr().err
    assert P.main(["add", str(tmp_path / "none.json")]) == 1  # no such file
    assert P.main(["add", str(write(tmp_path, {}))]) == 1
    capsys.readouterr()
    f = write(tmp_path, [item("Weekly flag budget")], "p.json")
    assert P.main(["add", str(f)]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("1 new: [") and out[0].endswith("] review: Weekly flag budget")
    assert out[1] == "down"  # conftest: no board, the idea is accepted all the same
    assert P.main(["add", str(f)]) == 0
    assert capsys.readouterr().out.startswith("no new idea")
    assert S.decisions()[P.changes()[0]["id"]]["choice"] == "implement"
