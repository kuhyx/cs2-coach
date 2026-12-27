"""coach.phonereview: a round review read on the phone is kept and never read again here."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

import pytest

from coach import gui_data as G, phonereview as P, roundreview as R
from tools import phone_prompt

# the app's test builds the same brief from the same file (app/test/data/round_brief_test.dart)
CASES = json.loads((Path(__file__).parent / "fixtures" / "round_brief.json").read_text())
READING = {"feedback": " Good plan. ", "read": "Right.", "plan": "Yes.", "corrections": ["a", ""],
           "lessons": ["flash first"], "drill_changes": [{"title": "x"}]}


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "DATA", tmp_path / "tracker.json")


def _post(**extra):
    G.apply("review", {"match": "m", "tick": 1, "round": 2, "seconds": 30, "note": "flash first", "uid": "u1"} | extra)
    return G.load_tracker()["reviews"]


@pytest.mark.parametrize("by", P.READERS)
def test_a_reading_from_the_phone_is_kept_and_never_read_again(data, by):
    with mock.patch.object(R, "queue") as queue:
        (r,) = _post(feedback=READING, read_by=by)
        (again,) = _post()  # the same uid resent: counted once, still not read
    queue.assert_called_once_with(r["id"])  # for the drill ideas only
    fb = r["feedback"]
    assert again == r and fb["status"] == "done" and fb["by"] == by and fb["feedback"] == "Good plan."
    assert fb["corrections"] == ["a"] and fb["drill_changes"] == [] and fb["builds_on"] == []
    with mock.patch.object(R, "run", return_value=fb) as run, mock.patch.object(R.ideas, "ensure"):
        R.main(["all"])
    run.assert_called_once_with(r["id"])
    assert G.load_tracker()["reviews"][0]["feedback"] == fb  # not reset to pending


def _phone_review(by="phoneClaude"):
    with mock.patch.object(R, "queue", return_value=False):  # did not start: the reading still stands
        (r,) = _post(feedback=READING, read_by=by)
    assert r["feedback"]["status"] == "done"
    return r["id"]


def test_the_pc_adds_only_the_drill_ideas(data, monkeypatch):
    from coach import sessionreview as S
    i = _phone_review()
    monkeypatch.setattr(R.claudegate, "paused", lambda: None)
    monkeypatch.setattr(S, "load", list)
    monkeypatch.setattr(S, "_done", dict)
    said = {"feedback": "other", "drill_changes": [{"drill": "d", "title": "t", "why": "w", "change": "c"}, "x"]}
    with mock.patch.object(S, "ask", return_value=said) as ask:
        fb = R.run(i)
    assert "give only the drill ideas" in ask.call_args.args[0]
    assert fb["feedback"] == "Good plan." and [c["id"] for c in fb["drill_changes"]] == [f"{i}-0"]
    assert "ideas_due" not in fb and G.load_tracker()["reviews"][0]["feedback"] == fb


def test_failed_drill_ideas_keep_the_reading(data, monkeypatch):
    from coach import sessionreview as S
    i = _phone_review()
    monkeypatch.setattr(R.claudegate, "paused", lambda: None)
    monkeypatch.setattr(S, "load", list)
    monkeypatch.setattr(S, "_done", dict)
    with mock.patch.object(S, "ask", return_value=None), mock.patch.object(S, "failed") as failed:
        fb = R.run(i)
    failed.assert_called_once()
    assert fb["status"] == "done" and "ideas_error" in fb and "ideas_due" not in fb
    with mock.patch.object(S, "ask", return_value={}):  # the review went meanwhile
        assert R.roundideas.add({"id": "gone"}, {"reviews": []}) == {}


def test_paused_keeps_the_reading_and_owes_the_ideas(data, monkeypatch):
    from coach import claudegate
    i = _phone_review()
    monkeypatch.setattr(R.claudegate, "paused", lambda: "paused")
    assert R._hold(i, "paused")["feedback"] == "Good plan." and R.run(i)["feedback"] == "Good plan."
    fb = G.load_tracker()["reviews"][0]["feedback"]
    assert fb["status"] == "done" and fb["ideas_due"]
    assert claudegate.held()[1] == [i]


def test_the_small_models_read_is_not_the_coachs(data):
    from coach import roundrepeat
    by = {k: {"note": "n", "answers": [], "feedback": {"status": "done", "read": "Right.", "lessons": ["l"], "by": k}}
          for k in P.READERS}
    assert roundrepeat.right(by["phoneClaude"]) and not roundrepeat.right(by["phoneModel"])
    assert R._short(by["phoneModel"])["lessons"] == [] and R._short(by["phoneClaude"])["lessons"] == ["l"]


@pytest.mark.parametrize("feedback, by", [
    (None, "phoneClaude"), (READING, None), (READING, "desktop"), ("text", "phoneModel"),
    (READING | {"plan": "  "}, "phoneModel"), (READING | {"read": 3}, "phoneClaude")])
def test_anything_else_is_read_by_the_pc(data, feedback, by):
    with mock.patch.object(R, "queue", return_value=True) as queue:
        (r,) = _post(feedback=feedback, read_by=by)
    queue.assert_called_once_with(r["id"])
    assert r["feedback"] == {"status": "pending"}


def test_the_apps_prompts_are_current(tmp_path, monkeypatch):
    assert phone_prompt.OUT.read_text() == phone_prompt.render(), "run: uv run python -m tools.phone_prompt"
    monkeypatch.setattr(phone_prompt, "OUT", tmp_path / "g.dart")
    assert phone_prompt.main() == 0 and (tmp_path / "g.dart").read_text() == phone_prompt.render()


def test_the_shared_brief_case(tmp_path, monkeypatch):
    for name, report in CASES["reports"].items():
        (tmp_path / f"{name}.json").write_text(json.dumps(report))
    monkeypatch.setattr(R, "MATCHES", tmp_path)
    monkeypatch.setattr(R.roundguide, "guide", lambda rep, f: f.get("guide"))  # the app gets it in the state
    assert json.loads(json.dumps(R.brief(CASES["review"], CASES["others"]))) == CASES["brief"]
