# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""Test holds fail CLOSED: any failure means "no hold", never "held"."""
from __future__ import annotations

from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from cs2_guard import _standdown


class Broken:
    def covers(self, gate: str) -> bool:
        raise OSError("holds file unreadable")

    def next_change(self, now: datetime) -> datetime | None:
        raise ValueError("bad hold")


class Next:
    def __init__(self, delta: timedelta | None) -> None:
        self.delta = delta
        self.asked: list[datetime] = []

    def next_change(self, now: datetime) -> datetime | None:
        self.asked.append(now)
        return None if self.delta is None else now + self.delta


def test_load_holds_imports_the_package(monkeypatch) -> None:
    fake = object()
    monkeypatch.setattr(_standdown, "importlib", SimpleNamespace(import_module=lambda n: fake))
    assert _standdown.load_holds() is fake


def test_load_holds_without_the_package_is_none(monkeypatch, caplog) -> None:
    def missing(name: str) -> object:
        raise ImportError(name)

    monkeypatch.setattr(_standdown, "importlib", SimpleNamespace(import_module=missing))
    assert _standdown.load_holds() is None
    assert "no hold will stand the gate down" in caplog.text


def test_no_holds_package_never_holds(monkeypatch) -> None:
    monkeypatch.setattr(_standdown, "holds", None)
    assert _standdown.active() is False
    assert _standdown.wait_s() == _standdown.HOLD_POLL_SECONDS


def test_a_broken_holds_is_no_hold_and_a_poll(monkeypatch, caplog) -> None:
    monkeypatch.setattr(_standdown, "holds", Broken())
    assert _standdown.active() is False
    assert _standdown.wait_s() == _standdown.HOLD_POLL_SECONDS
    assert "treating as no hold" in caplog.text and "polling instead" in caplog.text


def test_active_asks_for_this_gate(monkeypatch) -> None:
    asked: list[str] = []
    monkeypatch.setattr(_standdown, "holds", SimpleNamespace(covers=lambda g: asked.append(g) or 1))
    assert _standdown.active() is True and asked == ["cs2"]


@pytest.mark.parametrize(("delta", "wait"), [
    (None, 30.0),
    (timedelta(seconds=5), 5.5),
    (timedelta(minutes=10), 30.0),
    (timedelta(seconds=-60), 1.0),
])
def test_wait_until_the_next_change_capped(monkeypatch, delta, wait: float) -> None:
    holds = Next(delta)
    monkeypatch.setattr(_standdown, "holds", holds)
    assert _standdown.wait_s() == wait
    assert holds.asked[0].tzinfo is None  # holds speaks naive local time
