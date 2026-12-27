"""coach.roundreview: one drill change per pattern, builds_on notes to the open ideas (plan idea 1797713043657-8)."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

import pytest

from coach import gui_data as G, ideamarks, ideas, roundreview as R, sessionreview as S

FLAG = {"tick": 17283, "round": 3, "kind": "utility", "held": ["flashbang"]}
OLD = [{"drill": "peeks", "title": "Duels lost holding a flash: throw it, then win", "why": "w", "change": "c",
        "id": "4-0"},
       {"drill": "peeks", "title": "Score the whole burst", "why": "w", "change": "c", "id": "4-1"}]
BUILDS = [{"id": "4-0", "note": "round 3: a flash in hand again"}, {"id": "4-0", "note": "again"},
          {"id": "4-1", "note": "done already"}, {"id": "9-9", "note": "no such idea"}, {"id": "4-0"}, "x",
          {"id": "4-2", "note": " "}]
ANSWER = {"feedback": "Same as before: throw the flash.", "read": "Right.", "plan": "Yes.", "corrections": [],
          "lessons": ["flash first"], "drill_changes": [], "builds_on": BUILDS}


@pytest.fixture
def env(tmp_path: Path) -> Path:
    (tmp_path / "matches").mkdir()
    (tmp_path / "matches" / "m1.json").write_text(json.dumps({"map": "de_mirage", "flagged_rounds": [FLAG]}))
    return tmp_path


def review(**kw: object) -> dict:
    return {"date": "2026-12-19", "match": "m1", "tick": 17283, "round": 3, "note": "flash", "id": "5",
            "feedback": {"status": "pending"}} | kw


def test_the_prompt_asks_one_change_per_pattern(env: Path) -> None:
    earlier = review(id="4", feedback={"read": "Right: " + "r" * 400, "lessons": ["l"]})
    b = R.brief(review(), [earlier, review(id="3", match="gone", feedback=None)])
    assert b["earlier"][0]["kind"] == "utility" and b["earlier"][0]["read"] == ("Right: " + "r" * 400)[:300]
    assert b["earlier"][1]["kind"] is None and b["earlier"][1]["read"] == ""  # its match report is gone
    p = R.prompt(b)
    assert "At most ONE drill change per pattern" in p and "builds_on" in p and "2 or 3 sentences" in p
    assert '"builds_on": [{"id": str, "note": str}]' in R.SHAPE


def test_builds_on_reaches_the_idea_it_names(env: Path, capsys: pytest.CaptureFixture[str]) -> None:
    G.save_tracker({"reviews": [review(id="4", feedback={"status": "done", "drill_changes": OLD}), review()]})
    with mock.patch.object(ideamarks, "marks", return_value={"4-1": "Done: abc"}), \
            mock.patch.object(S, "ask", return_value=ANSWER):
        fb = R.run("5")
    # only the open or accepted ideas it knows of, one note each; a done one, an unknown one or no note: none
    assert fb["builds_on"] == [{"id": "4-0", "note": "round 3: a flash in hand again"}]
    assert fb["drill_changes"] == []
    with mock.patch.object(S, "ask", return_value=ANSWER | {"builds_on": "x"}):
        assert R.run("5")["builds_on"] == []
    with mock.patch.object(S, "ask", return_value=ANSWER | {"builds_on": [
            {"id": f"4-{n}", "note": "n"} for n in range(5)]}), \
            mock.patch.object(R, "_texts", return_value=[]):
        G.save_tracker({"reviews": [review(id="4", feedback={"drill_changes": [
            dict(OLD[0], id=f"4-{n}", title=f"idea number {n} of five") for n in range(5)]}), review()]})
        assert len(R.run("5")["builds_on"]) == 3  # at most 3
    G.save_tracker({"reviews": [review(id="4", feedback={"status": "done", "drill_changes": OLD}),
                                review(feedback={"status": "done", "builds_on": [ANSWER["builds_on"][0]]}),
                                review(id="6", round=9, feedback=None)]})
    got = R.roundideas.also([OLD[0], OLD[1], {"title": "no id"}])
    assert got[0]["also"] == ["round review 5 (2026-12-19, round 3): round 3: a flash in hand again"]
    assert "also" not in got[1] and got[2] == {"title": "no id"}
    # the implementer of 4-0 reads it in its listing
    with mock.patch.object(ideamarks, "marks", return_value={"4-1": "Done: abc"}):
        assert ideas.main(["list"]) == 0
    out = capsys.readouterr().out
    assert "## [4-0]" in out and "Builds on it: round review 5 (2026-12-19, round 3): round 3: a flash" in out
    assert "[4-1]" not in out
