# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""Hermetic defaults for every test: no real ledger, key, pools, holds or coach."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
import json
from typing import TYPE_CHECKING

import pytest

from cs2_guard import _coach, _drills, _flutter, _ledger, _standdown, _verdict
from cs2_guard._constants import quota_for
from cs2_guard.tests import _display_guard

if TYPE_CHECKING:
    from pathlib import Path

KEY = b"test-key"
NOON = datetime(2026, 12, 16, 12, 0).astimezone()  # a Wednesday: 40 min


def row(day: date, minutes: int, entry: str, *, key: bytes = KEY, drill: str = "strafe") -> dict[str, object]:
    out: dict[str, object] = {
        "entry_id": entry, "kind": "credit", "day": day.isoformat(),
        "created_at": "x", "amount": 1, "device": "pc",
        "detail": {"drill": drill, "active_min": minutes},
    }
    out["hmac"] = _ledger.signature(out, key)
    return out


@dataclass
class World:
    """The faked outside: ledger rows, the two pools, a hold."""

    ledger: Path
    free: set[date] = field(default_factory=set)
    sick: set[date] = field(default_factory=set)
    hold: bool = False

    def credit(self, day: date, minutes: int, *, key: bytes = KEY, drill: str = "strafe") -> None:
        rows = json.loads(self.ledger.read_text())["entries"] if self.ledger.exists() else []
        rows.append(row(day, minutes, f"e{len(rows)}", key=key, drill=drill))
        self.ledger.write_text(json.dumps({"entries": rows}))

    def covers(self, gate: str, now: datetime | None = None) -> bool:
        del gate, now
        return self.hold

    def next_change(self, now: datetime) -> datetime | None:
        del now


@pytest.fixture(autouse=True, scope="session")
def _private_display() -> None:
    """Abort before any test (so any Tk root) on a non-xvfb-run DISPLAY."""
    _display_guard.enforce()


@pytest.fixture(autouse=True)
def _no_flutter(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Tk, also on a PC that has the program; test_flutter.py puts a fake one there."""
    monkeypatch.setattr(_flutter, "PROGRAM", tmp_path / "none")
    monkeypatch.setattr(_flutter.WINDOWS, "broken", False)


@pytest.fixture(autouse=True)
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> World:
    fake = World(ledger=tmp_path / "ledger.json")
    key = tmp_path / "hmac.key"
    key.write_bytes(KEY)
    monkeypatch.setattr(_verdict, "LEDGER", fake.ledger)
    monkeypatch.setattr(_verdict, "KEY_FILE", key)
    monkeypatch.setattr(_verdict, "local_today", lambda: NOON)
    monkeypatch.setattr("freedays.is_free_day", lambda day, **_k: day in fake.free)
    monkeypatch.setattr("sickdays.is_sick_day", lambda day, **_k: day in fake.sick)
    monkeypatch.setattr(_standdown, "holds", fake)

    def no_coach(*args: str) -> object:
        raise _coach.CoachError(f"no coach in tests: {args}")

    monkeypatch.setattr(_coach, "_call", no_coach)
    monkeypatch.setattr(_drills, "week_cap", lambda day: None)  # every gate passed: the full game minutes
    monkeypatch.setattr(_drills, "quota", quota_for)  # the plan week's minutes: the base tiers
    return fake
