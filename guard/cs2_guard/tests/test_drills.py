"""The week's game cap follows the coach's drill gates (kuhy, 2026-12-19: "60 minutes")."""

from datetime import date
import json
from pathlib import Path

import pytest

from cs2_guard import _drills

DAY = date(2026, 12, 19)


@pytest.fixture
def coach(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A coach checkout: the plan, its drills, the tracker; the real coach/today.py."""
    import importlib  # noqa: PLC0415

    real = importlib.reload(_drills)  # conftest stubs week_cap: the module's own
    (tmp_path / "drill").mkdir()
    (tmp_path / "drill" / "a.json").write_text(json.dumps({"id": "a", "target": 10, "higher": True}))
    plan = {"drills": ["a", {"id": "old", "target": 1, "off": "x"}], "pass_streak": 2,
            "games_h_until_gates": 1}
    (tmp_path / "drills.json").write_text(json.dumps(plan))
    monkeypatch.setattr(real, "PLAN", tmp_path / "drills.json")
    monkeypatch.setattr(real, "TRACKER", tmp_path / "tracker.json")
    real._cache.clear()
    return tmp_path


def sessions(path: Path, *values: int) -> None:
    rows = [{"drill": "a", "date": f"2026-12-1{i}", "value": v} for i, v in enumerate(values)]
    path.write_text(json.dumps({"sessions": rows}))


def test_an_open_gate_caps_the_week_at_the_plans_hour(coach: Path) -> None:
    assert _drills.week_cap(DAY) == 60  # no tracker yet: no session passed
    sessions(coach / "tracker.json", 12, 5)
    assert _drills.week_cap(DAY) == 60


def test_every_gate_passed_lifts_the_cap(coach: Path) -> None:
    sessions(coach / "tracker.json", 5, 12, 11)
    assert _drills.week_cap(DAY) is None
    assert _drills.week_cap(DAY) is None  # from the cache


def test_a_plan_without_the_cap_asks_the_full_games(coach: Path) -> None:
    plan = json.loads((coach / "drills.json").read_text())
    del plan["games_h_until_gates"]
    (coach / "drills.json").write_text(json.dumps(plan))
    assert _drills.week_cap(DAY) is None


def test_a_missing_coach_module_is_an_import_error(coach: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_drills, "TODAY", coach / "nope.txt")
    monkeypatch.setattr(_drills, "_module", [])
    with pytest.raises(ImportError):
        _drills.week_cap(DAY)
