"""coach.ideas: review ideas without repeats, aware of earlier ones, all worked off by one board task
(no real board, no real git log)."""
from __future__ import annotations

import io
import json
from pathlib import Path
from unittest import mock
from urllib.error import URLError

import pytest

from coach import ideas as I
from coach import sessionreview as S


def ch(i: str, drill: str = "spray", title: str = "longer spray reps", **kw: str) -> dict:
    return {"id": i, "drill": drill, "title": title, "change": "c" * 300, "why": "w"} | kw


def test_same_and_dedupe() -> None:
    a = ch("1-0")
    assert I.same(a, ch("x", title="Longer spray reps please"))
    assert not I.same(a, ch("x", drill="flow"))
    assert not I.same(a, ch("x", title="fewer bots"))
    assert not I.same(a, ch("x", title="a b"))  # no words to compare: the titles differ
    assert I.same(ch("x", title="A b "), ch("y", title="a b"))
    new = [ch("n0", title="longer spray reps!"), ch("n1", title="fewer bots"), ch("n2", title="fewer bots now")]
    assert [c["id"] for c in I.dedupe(new, [a])] == ["n1"]


REVIEWS = [  # newest first, as sessionreview.load() gives them
    {"id": "3", "review": {"drill_changes": [ch("3-0")]}},
    {"id": "2", "review": {"drill_changes": [ch("2-0", choice="implement"), ch("2-1", choice="change", note="n"),
                                             ch("2-2", choice="skip"), ch("2-3", choice="implement")]}},
    {"id": "1", "review": None},
    {"id": "0", "review": {"drill_changes": [ch("0-0")]}},
]
DONE = {"2-0": "Done: abc", "2-3": "Skipped (kuhy: no)"}


def test_earlier_fates_context_and_left(monkeypatch: pytest.MonkeyPatch) -> None:
    got = I.earlier(REVIEWS, DONE, skip="3")
    assert [(p["id"], p["fate"]) for p in got] == [
        ("0-0", "open"), ("2-0", "done"), ("2-1", "accepted"), ("2-2", "skipped"), ("2-3", "skipped")]
    assert len(got[0]["change"]) == 200
    assert I.context([]) == ""
    assert I.context(got).startswith("\n\nEARLIER IDEAS") and '"2-0"' in I.context(got)
    monkeypatch.setattr(I, "MAX_EARLIER", 3)  # over the cap: the oldest open ones go, the rest stay
    assert [p["id"] for p in I.earlier(REVIEWS, DONE)] == ["2-0", "2-1", "2-2", "2-3"]
    todo = I.left(REVIEWS, DONE)
    assert [c["id"] for c in todo] == ["0-0", "2-1", "3-0"]
    full = I.listing(todo)
    assert full.startswith("3 ideas left") and "## [3-0]" in full and "kuhy's note (it wins): n" in full
    first = I.listing(todo, first=True)
    assert first.startswith("3 ideas left") and "## [0-0]" in first and "[2-1]" not in first
    assert I.listing([]) == I.NONE
    assert "Work 6 at once" in I.listing(todo, par=6) and "spray: 0-0, 2-1, 3-0" in I.listing(todo, par=6)
    assert "6 at once" in I.body(3, 6) and "Work on 6 ideas at once" in I.body(3, 6) and "Keep all 6 busy" in I.body(3, 6)
    assert "1 at once" in I.body(3) and "Work on 1 ideas at once" in I.body(3)
    assert I.THROWS in I.body(3) and "never by how fast he threw" in I.THROWS  # kuhy, 2026-12-20
    assert I.HUD in I.body(3) and "one sentence at all times" in I.HUD  # the HUD: one big sentence (kuhy, 2026-12-20)


class Resp(io.BytesIO):
    def __enter__(self) -> Resp:  # noqa: PYI034
        return self

    def __exit__(self, *a: object) -> None:
        self.close()


def test_token_and_call() -> None:
    page = b'<meta name="todoimpl-csrf" content="TOK">'
    with mock.patch.object(I.urllib.request, "urlopen", return_value=Resp(page)):
        assert I.token() == "TOK"
    with mock.patch.object(I.urllib.request, "urlopen", return_value=Resp(b"<html>")):
        assert I.token() is None
    assert I.token() is None  # conftest: the board is a closed port
    with mock.patch.object(I.urllib.request, "urlopen", return_value=Resp(b'{"ok": true}')) as op:
        assert I._call("/api/x", "TOK", {"a": 1}) == {"ok": True}
    req = op.call_args[0][0]
    assert req.get_header("X-todoimpl-token") == "TOK" and req.get_header("Origin") == I.BOARD
    assert json.loads(req.data) == {"a": 1} and req.full_url == I.BOARD + "/api/x" and req.method == "POST"
    with mock.patch.object(I.urllib.request, "urlopen", return_value=Resp(b"")) as op:
        assert I._call("/api/task/t", "TOK") == {}
    assert op.call_args[0][0].method == "GET" and op.call_args[0][0].data is None


def write_reviews(*reviews: dict) -> None:
    S.REVIEWS.mkdir(parents=True, exist_ok=True)
    for r in reviews:
        (S.REVIEWS / f"{r['id']}.json").write_text(json.dumps(r))


class Board:
    """The board's answers by path; each call kept."""

    def __init__(self, card: dict | None = None, fail: str = "") -> None:
        self.card, self.fail, self.calls = card, fail, []

    def __call__(self, path: str, tok: str, body: dict | None = None) -> dict:
        self.calls.append((path, body))
        if self.fail and path.endswith(self.fail):
            raise URLError("down")
        if path == "/api/new-task":
            return {"ok": True, "task": {"id": "card-1"}}
        return {"card": self.card} if body is None else {"ok": True}


def test_ensure_one_task_for_every_idea(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture) -> None:
    assert I.ensure() == "none"  # no reviews: nothing to do
    write_reviews({"id": "5", "review": {"drill_changes": [ch("5-0"), ch("5-1", title="fewer bots")]}})
    assert I.ensure() == "down"  # conftest: no board; every idea is accepted all the same
    assert {k: v["choice"] for k, v in S.decisions().items()} == {"5-0": "implement", "5-1": "implement"}
    assert "[5-1]" in S.QUEUE.read_text()
    monkeypatch.setattr(I, "token", lambda: "TOK")
    board = Board()
    monkeypatch.setattr(I, "_call", board)
    assert I.ensure() == "started"  # no task yet: one new task for all of them, pinned to Opus
    assert [p for p, _ in board.calls] == ["/api/new-task", "/api/task/card-1/model"]
    assert board.calls[0][1]["repo"] == "kuhyx/cs2-coach" and "2 are open now" in board.calls[0][1]["body"]
    assert "2 at once" in board.calls[0][1]["body"]  # the most ideas one review has
    assert board.calls[1][1] == {"model": "claude-opus-5-5"}
    assert json.loads(I.TASK.read_text())["told"] == ["5-0", "5-1"]
    board.card, board.calls = {"status": "working", "actions": [{"id": "send"}]}, []
    assert I.ensure() == "busy"  # it works on them and knows them all
    write_reviews({"id": "6", "review": {"drill_changes": [ch("6-0", title="new thing")]}})
    assert I.ensure() == "told"  # a new one: a note to the same task, no second task
    assert board.calls[-1][0] == "/api/task/card-1/send" and "new ones at the end of the list: 6-0" in \
        board.calls[-1][1]["text"]
    board.card = {"status": "finished", "actions": [{"id": "send"}]}
    assert I.ensure() == "busy"  # stopped with ideas left, but just told: no flood of notes
    st = json.loads(I.TASK.read_text())
    I.TASK.write_text(json.dumps(st | {"t": st["t"] - I.NUDGE_S}))
    assert I.ensure() == "told"  # stopped with ideas left a while: told to keep going
    assert "new ones" not in board.calls[-1][1]["text"] and "2 ideas at once" in board.calls[-1][1]["text"]
    I.TASK.write_text(json.dumps(st | {"t": 0}))
    board.fail = "/send"
    assert I.ensure() == "down"
    board.fail, board.card, board.calls = "", {"status": "done", "actions": []}, []
    assert I.ensure() == "started"  # its card is done: a new task takes over
    board.card = None
    board.fail = "card-1"  # the card is gone from the board (404)
    assert I.ensure() == "started"
    monkeypatch.setattr(I, "_call", lambda p, t, b=None: {"ok": True, "note": "n"} if b else {"card": {}})
    I.TASK.write_text("[]")
    assert I.ensure() == "started" and json.loads(I.TASK.read_text())["task"] == ""  # no card id: no pin
    monkeypatch.setattr(I.ideamarks, "marks", lambda: {"5-0": "Done: a", "5-1": "Done: b", "6-0": "Skipped (c: Skip [6-0])"})
    assert I.ensure() == "none"
    assert I.main(["next"]) == 0 and capsys.readouterr().out.strip() == I.NONE
    monkeypatch.setattr(I.ideamarks, "marks", dict)
    assert I.main(["list"]) == 0 and "## [6-0]" in capsys.readouterr().out
    assert I.main(["next"]) == 0 and "## [6-0]" not in capsys.readouterr().out
    monkeypatch.setattr(I.ideamarks, "unshipped", lambda done: {"5-0": "abc on todo/a, 2 days ago"})
    assert I.main(["next", "spray"]) == 0  # the one on a branch only is not handed out while another is left
    assert "## [5-1]" in (out := capsys.readouterr().out) and "NOT SHIPPED" not in out
    assert I.main(["list"]) == 0
    assert "NOT SHIPPED: abc on todo/a, 2 days ago. Minutes old" in capsys.readouterr().out
    monkeypatch.setattr(I.ideamarks, "unshipped", lambda done: {})
    assert I.main(["next", "nope"]) == 0 and capsys.readouterr().out.strip() == I.NONE  # a lane with none left
    assert I.main(["next", "spray"]) == 0 and "## [5-0]" in capsys.readouterr().out
    with mock.patch.object(I.sys, "argv", ["x"]), mock.patch.object(I, "ensure", return_value="busy"):
        assert I.main() == 0 and capsys.readouterr().out.strip() == "busy"


def test_state_file(tmp_path: Path) -> None:
    assert I._state() == {}
    I.TASK.write_text("{")
    assert I._state() == {}


def test_failed_reviews_of_different_ids_are_different_ideas_until_done() -> None:
    a = {"drill": "review", "title": "Failed: Session review 1798454969"}
    b = {"drill": "review", "title": "Failed: Session review 1798456040"}
    old = {"drill": "review", "title": "Session review 1797606364 failed: make it pass, then rerun it", "fate": "done"}
    assert not I.same(a, b) and not I.same(a, old)
    assert I.dedupe([a], [b, old]) == [a]
    for fate in ("accepted", "open"):  # still being worked on: one idea
        assert I.dedupe([a], [a | {"fate": fate}]) == []
    for fate in ("done", "skipped"):  # it failed again after that: worked on again
        assert I.dedupe([a], [a | {"fate": fate}]) == [a]
    assert I.dedupe([a, a], []) == [a]
