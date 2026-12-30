"""coach.lockdays: a day is done only when the lock owes nothing for it (kuhy, 2026-12-17: "did I
already invest enough time to justify no drills on sunday/saturday and friday?")."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from coach import lockdays
from coach import today as T
from test_today import PLAN

ROWS = [{"day": "2026-12-17", "asks": 40, "minutes": 104, "bank": 0, "owed": 0},
        {"day": "2026-12-18", "asks": 80, "minutes": 0, "bank": 64, "owed": 16}]


def fake_guard(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, out: str, code: int = 0) -> Path:
    calls = tmp_path / "calls"
    script = tmp_path / "guard.sh"
    script.write_text(f"#!/bin/sh\necho x >> {calls}\ncat <<'X'\n{out}\nX\nexit {code}\n")
    script.chmod(0o755)
    monkeypatch.setattr(lockdays, "GUARD", [str(script)])
    return calls


def test_owed_per_day_from_the_lock(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_guard(tmp_path, monkeypatch, json.dumps(ROWS))
    assert lockdays.days() == ROWS
    assert lockdays.owed() == {"2026-12-17": 0, "2026-12-18": 16}
    assert lockdays.left() == {}  # a lock from before drills_left
    fake_guard(tmp_path, monkeypatch, json.dumps([r | {"drills_left": 16} for r in ROWS]))
    lockdays._CACHE.clear()
    assert lockdays.left() == {"2026-12-17": 16, "2026-12-18": 16}


def test_one_ask_until_the_ledger_changes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = fake_guard(tmp_path, monkeypatch, json.dumps(ROWS))
    monkeypatch.setattr(lockdays.ledger, "LEDGER", tmp_path / "ledger.json")
    lockdays.days(), lockdays.days()
    assert calls.read_text().count("x") == 1
    (tmp_path / "ledger.json").write_text("{}")
    lockdays.days()
    assert calls.read_text().count("x") == 2


@pytest.mark.parametrize(("out", "code"), [("[]", 1), ("not json", 0), ('{"day": 1}', 0), ('[{"day": "x"}]', 0)])
def test_the_lock_cant_say(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, out: str, code: int) -> None:
    fake_guard(tmp_path, monkeypatch, out, code)
    assert lockdays.days() is None and lockdays.owed() is None and lockdays.left() is None


def test_the_lock_missing() -> None:
    assert lockdays.owed() is None  # conftest: no guard there


def test_a_day_played_ahead_is_done_only_once_the_lock_is_paid() -> None:
    s = [{"drill": "b", "date": "2026-12-15", "for": "2026-12-16", "value": 1, "verified": True}]
    day, b = date(2026, 12, 16), {"2026-12-16": {"b": 15}}  # its 15 minutes played
    assert [(i["done"], i["owed"]) for i in T.items(PLAN, s, day, {"2026-12-16": 130}, b)] == [(False, 130)]
    assert [(i["done"], i["owed"]) for i in T.items(PLAN, s, day, {"2026-12-16": 0}, b)] == [(True, 0)]
    assert [(i["done"], i["owed"]) for i in T.items(PLAN, s, day, None, b)] == [(True, 0)]
    # paid by the bank with no drill minutes: done too, as the daily limits say (kuhy, 2026-12-29)
    assert [(i["done"], i["drilled"]) for i in T.items(PLAN, s, day, {"2026-12-16": 0})] == [(True, False)]


def test_today_asks_the_lock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lockdays, "owed", lambda: {"2026-12-15": 7})
    monkeypatch.setattr(lockdays, "left", lambda: {"2026-12-15": 7})
    monkeypatch.setattr("coach.gui_data.plan", lambda: PLAN)
    monkeypatch.setattr("coach.gui_data.load_tracker", lambda: {"sessions": []})
    assert T.today(date(2026, 12, 15))["items"][0]["owed"] == 7
