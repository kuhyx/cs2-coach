"""coach.chatideas: what he asks for in game chat is the builder's next job."""
from __future__ import annotations

from unittest import mock

from coach import chatideas as C
from coach import ideas, ideasprompt


def test_add_is_an_idea_before_every_other_one() -> None:
    assert C.changes() == []
    i = C.add("peeks", {"title": "Louder killer steps", "change": "Double them"}, "steps louder pls")
    assert i and i.endswith("-0")
    other = {"id": "1-0", "drill": "peeks", "title": "Old review idea", "choice": "implement"}
    got = ideas._changes([{"id": "1", "review": {"drill_changes": [other]}}])
    assert [c["id"] for c in got][:2] == [i, "1-0"]
    assert "steps louder pls" in got[0]["why"]


def test_the_same_ask_within_the_hour_is_one() -> None:
    a = {"title": "Louder killer steps", "change": "Double them"}
    i = C.add("peeks", a, "louder")
    assert C.add("peeks", a, "LOUDER") == i
    with mock.patch.object(C.time, "time", return_value=C.time.time() + 7200):
        assert C.add("peeks", a, "still not louder") != i
    assert len(C.changes()) == 2


def test_no_change_and_a_broken_file() -> None:
    assert C.add("peeks", None, "hi") is None
    assert C.add("peeks", {"title": "x"}, "hi") is None
    C.FILE.write_text("{}")
    assert C.changes() == []


def test_start_tells_the_builder_and_does_not_wait() -> None:
    with mock.patch.object(C.subprocess, "Popen") as p:
        C.start()
    assert p.call_args[0][0][1:] == ["-m", "coach.ideas"]


def test_the_builder_is_told_his_come_first() -> None:
    assert ideasprompt.first([]) == ""
    assert "FIRST" in ideasprompt.keep_going(2, ["5-0"], 3, "next", "NONE", ["5-0"])
