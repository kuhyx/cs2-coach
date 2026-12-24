"""tools/shipcoach.py: only a change without a bot e2e ships from the small lane of the PC's build queue."""
from __future__ import annotations

from pathlib import Path

import pytest

from tools import shipcoach as S

REPO = Path(__file__).resolve().parent.parent


@pytest.fixture
def shipped(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    calls: list[list[str]] = []
    monkeypatch.setattr(S.ship, "main", lambda argv: calls.append(argv) or 0)
    monkeypatch.setattr(S.ship, "staged", lambda: ["README.md"])
    monkeypatch.setattr(S.ship, "unpushed", lambda: (0, []))
    return calls


def test_a_change_without_a_drill_ships(shipped: list[list[str]]) -> None:
    assert S.main(["-m", "x", "--deploy"]) == 0
    assert shipped == [["-m", "x", "--deploy"]]


def test_a_drill_in_the_staged_change_is_refused(shipped: list[list[str]], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(S.ship, "staged", lambda: ["plugins/DrillCore/Keep.cs"])
    assert S.main(["-m", "x"]) == 1
    assert not shipped


def test_a_drill_in_an_unpushed_commit_is_refused(shipped: list[list[str]], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(S.ship, "unpushed", lambda: (1, ["plugins/DrillCore/Keep.cs"]))
    assert S.main(["-m", "x"]) == 1
    assert not shipped


def test_an_e2e_asked_for_by_name_is_refused(shipped: list[list[str]]) -> None:
    assert S.main(["-m", "x", "--drill", "trade"]) == 1
    assert S.main(["-m", "x", "--dr=trade"]) == 1
    assert not shipped


def test_the_build_queue_knows_it_is_small() -> None:
    assert "# buildlock: small tools.shipcoach" in (REPO / "pyproject.toml").read_text().splitlines()
