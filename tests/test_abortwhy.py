"""A lock that ends a session says why, and whether he was still playing (coach.aborting, review 1798832736)."""
from __future__ import annotations

import gzip
import json
import sys
import time
from pathlib import Path

import pytest

from coach import aborting, history, practice, session_cli, sessionreview


def key_log(ago: float) -> None:
    """A key log whose last event is `ago` seconds old."""
    aborting.INPUTS.mkdir()
    with gzip.open(aborting.INPUTS / "k.csv.gz", "wt") as f:
        f.write(f"# anchor unix={time.time() - ago:.3f} xtime=100000\n99000,k+,w,,\n100000,m,,1.00,0.00\n")


@pytest.mark.parametrize(("ago", "cut"), [(2.4, True), (45.0, False)])
def test_a_locks_drop_says_why_and_how_long_he_was_quiet(ago: float, cut: bool) -> None:
    key_log(ago)
    aborting.note(why="CS2 not in front")
    got = aborting.facts(time.time() - 60)
    assert (got["ended_by"], got["ended_why"], got["cut_while_playing"]) == ("lock", "CS2 not in front", cut)
    assert got["ended_idle_s"] == pytest.approx(ago, abs=1)


def test_no_input_logged_and_no_reason_given() -> None:
    aborting.note()
    assert aborting.facts(time.time() - 60) == {
        "ended_by": "lock", "ended_why": None, "ended_idle_s": None, "cut_while_playing": False}


def test_his_own_abort_and_an_earlier_one_carry_no_reason() -> None:
    aborting.note(True)
    assert aborting.facts(time.time() - 60) == {"ended_by": "him"}
    assert aborting.facts(time.time() + 5) == {"ended_by": None}


def test_the_history_row_keeps_it(tmp_path: Path) -> None:
    key_log(3.0)
    aborting.note(why="left the map")
    a = {"drill": "trade", "server": "s1", "how": "steam", "started": time.time() - 60}
    (active := tmp_path / "active.json").write_text(json.dumps(a))
    history.record(active, "dropped", lambda _: {"server_ready": True, "seen_map": True})
    got = history.load()[-1]["evidence"]
    assert (got["ended_why"], got["cut_while_playing"]) == ("left the map", True)


def test_the_cli_passes_the_locks_reason_on(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    got: list[str] = []
    monkeypatch.setattr(practice, "abort", lambda why="": got.append(why))
    for argv in (["--abort", "--why", "no input on the map"], ["--abort"]):
        monkeypatch.setattr(sys, "argv", ["coach.practice", *argv])
        session_cli.main()
    assert got == ["no input on the map", ""]


def test_the_review_is_told_to_blame_the_system_for_a_cut_session_only() -> None:
    assert aborting.ASK in sessionreview.prompt({"session": {"evidence": {"cut_while_playing": True}}})
    assert aborting.ASK not in sessionreview.prompt({"session": {"evidence": None}})
