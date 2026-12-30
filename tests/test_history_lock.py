"""coach.history.locked and rewrite: a session line written again (as coach.naderesume does) under
the lock an append takes too, read again inside it, so a line appended meanwhile is not lost
(a follow-up to b078359, which rewrote data/history.jsonl with no lock)."""
from __future__ import annotations

import fcntl
import json
from pathlib import Path

import pytest

from coach import history


def _lines(*rows: dict) -> str:
    return "".join(json.dumps(r) + "\n" for r in rows)


def test_rewrite_keeps_a_line_appended_after_the_caller_read() -> None:
    old, new = {"drill": "dm", "started": 1.0}, {"drill": "dm", "started": 1.0, "demo": True}
    history.HISTORY.write_text(_lines(old) + "not json\n[1]\n")
    assert history.load()[0] == old  # the writer read the session here...
    with history.HISTORY.open("a") as f:  # ...then another session's line came
        f.write(_lines({"drill": "strafe", "started": 2.0}))
    assert history.rewrite(new)
    assert [r.get("demo") for r in history.load()] == [True, None]
    assert history.HISTORY.read_text().splitlines()[1:3] == ["not json", "[1]"]  # the rest as it was
    assert not history.HISTORY.with_suffix(".tmp").exists()


def test_rewrite_without_its_line() -> None:
    assert history.rewrite({"drill": "dm", "started": 1.0}) is False  # no file
    history.HISTORY.write_text("not json\n" + _lines({"drill": "dm", "started": 2.0}, {"drill": "xhair", "started": 1.0}))
    assert history.rewrite({"drill": "dm", "started": 1.0}) is False


def test_append_and_rewrite_hold_the_same_lock(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    taken: list[bool] = []

    def probe() -> None:
        with open(history.HISTORY.with_suffix(".lock"), "w") as lk:
            try:
                fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
                taken.append(False)
            except BlockingIOError:
                taken.append(True)
    with history.locked():
        probe()
    probe()
    assert taken == [True, False]  # held inside, free after
    real = history.locked
    seen: list[bool] = []

    def spy():  # type: ignore[no-untyped-def]
        seen.append(True)
        return real()
    monkeypatch.setattr(history, "locked", spy)
    active = tmp_path / "active.json"
    active.write_text(json.dumps({"drill": "strafe", "started": 3.0}))
    history.record(active, "stale", lambda a: {})
    history.rewrite({"drill": "strafe", "started": 3.0})
    assert len(seen) == 2 and len(history.load()) == 1
