"""coach.ideas: review ideas without repeats, aware of earlier ones, sent to todoImplementer (no real board)."""
from __future__ import annotations

import io
import json
import subprocess
from pathlib import Path
from unittest import mock
from urllib.error import URLError

import pytest

from coach import ideas as I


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


def test_shipped() -> None:
    log = subprocess.CompletedProcess([], 0, "Fix x ([12-3])\n\n[4-0] and [a-b]\n", "")
    with mock.patch.object(I.subprocess, "run", return_value=log):
        assert I.shipped() == {"12-3", "4-0"}
    with mock.patch.object(I.subprocess, "run", side_effect=OSError):
        assert I.shipped() == set()


def test_earlier_fates_and_context(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(I, "shipped", lambda: {"2-1"})
    reviews = [  # newest first, as sessionreview.load() gives them
        {"id": "3", "review": {"drill_changes": [ch("3-0")]}},
        {"id": "2", "review": {"drill_changes": [ch("2-0", choice="implement"), ch("2-1", choice="change"),
                                                 ch("2-2", choice="skip"), ch("2-3", choice="implement")]}},
        {"id": "1", "review": None},
        {"id": "0", "review": {"drill_changes": [ch("0-0")]}},
    ]
    done = {"2-0": "Done: abc", "2-3": "Skipped (kuhy: no)"}
    got = I.earlier(reviews, done, skip="3")
    assert [(p["id"], p["fate"]) for p in got] == [
        ("0-0", "open"), ("2-0", "done"), ("2-1", "done"), ("2-2", "skipped"), ("2-3", "skipped")]
    assert len(got[0]["change"]) == 200
    monkeypatch.setattr(I, "shipped", set)
    assert I.earlier(reviews[1:2], {})[1]["fate"] == "accepted"
    monkeypatch.setattr(I, "MAX_EARLIER", 3)  # over the cap: the oldest open ones go, the rest stay
    assert [p["id"] for p in I.earlier(reviews, done)] == ["2-0", "2-1", "2-2", "2-3"]
    assert I.context([]) == ""
    assert I.context(got).startswith("\n\nEARLIER IDEAS") and '"2-0"' in I.context(got)


class Resp(io.BytesIO):
    def __enter__(self) -> Resp:
        return self

    def __exit__(self, *a: object) -> None:
        self.close()


def test_token() -> None:
    page = b'<meta name="todoimpl-csrf" content="TOK">'
    with mock.patch.object(I.urllib.request, "urlopen", return_value=Resp(page)):
        assert I.token() == "TOK"
    with mock.patch.object(I.urllib.request, "urlopen", return_value=Resp(b"<html>")):
        assert I.token() is None
    assert I.token() is None  # conftest: the board is a closed port


def test_send_each_once_pinned_to_opus(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    posts: list[tuple[str, dict, str]] = []
    replies = iter([{"ok": True, "task": {"id": "card-1"}}, {"ok": True}, {"ok": True, "task": "card-2"},
                    {"ok": True}, URLError("down"), {"ok": True, "note": "n"}])

    def post(path: str, body: dict, tok: str) -> dict:
        posts.append((path, body, tok))
        r = next(replies)
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(I, "token", lambda: "TOK")
    monkeypatch.setattr(I, "_post", post)
    assert I.send("r1", []) == {}
    assert I.send("r1", [ch("r1-0"), ch("r1-1"), {"title": "no id"}]) == {"r1-0": "card-1", "r1-1": "card-2"}
    assert posts[0][0] == "/api/new-task" and posts[0][1]["repo"] == "kuhyx/cs2-coach"
    assert posts[0][1]["title"] == "spray: longer spray reps" and "[r1-0] in the commit" in posts[0][1]["body"]
    assert f"{I.ROOT}/data/reviews/r1.json" in posts[0][1]["body"]
    assert posts[1] == ("/api/task/card-1/model", {"model": "claude-opus-5-5"}, "TOK")
    assert I.send("r1", [ch("r1-0")]) == {}  # sent before: never twice
    assert I.send("r2", [ch("r2-0")]) == {}  # the board failed: tried again next time
    assert I.send("r2", [ch("r2-0")]) == {"r2-0": ""}  # no card id: nothing to pin
    assert set(json.loads(I.SENT.read_text())) == {"r1-0", "r1-1", "r2-0"}
    I.SENT.write_text("[]")
    assert I._sent() == {}
    monkeypatch.setattr(I, "token", lambda: None)
    assert I.send("r3", [ch("r3-0")]) == {}  # the board is down


def test_post_sends_the_token() -> None:
    with mock.patch.object(I.urllib.request, "urlopen", return_value=Resp(b'{"ok": true}')) as op:
        assert I._post("/api/x", {"a": 1}, "TOK") == {"ok": True}
    req = op.call_args[0][0]
    assert req.get_header("X-todoimpl-token") == "TOK" and req.get_header("Origin") == I.BOARD
    assert json.loads(req.data) == {"a": 1} and req.full_url == I.BOARD + "/api/x"
