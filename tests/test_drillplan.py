"""coach.drillplan: the plan's drills each in their own file, read back whole and in order."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from coach import drillplan


def test_ids_are_read_from_their_files_and_dicts_kept(tmp_path: Path) -> None:
    (tmp_path / "drill").mkdir()
    (tmp_path / "drill" / "a.json").write_text(json.dumps({"id": "a", "minutes": 10}))
    f = tmp_path / "drills.json"
    f.write_text(json.dumps({"start_date": "2026-12-15", "drills": ["a", {"id": "b"}]}))
    assert drillplan.read(f) == {"start_date": "2026-12-15", "drills": [{"id": "a", "minutes": 10}, {"id": "b"}]}


def test_the_real_plan_has_every_drill_file_and_each_its_own_id() -> None:
    p = drillplan.read()
    ids = json.loads(drillplan.DRILLS.read_text())["drills"]
    assert [d["id"] for d in p["drills"]] == ids
    assert sorted(f.stem for f in (drillplan.DRILLS.parent / "drill").glob("*.json")) == sorted(ids)


def test_a_missing_drill_file_is_an_oserror(tmp_path: Path) -> None:
    f = tmp_path / "drills.json"
    f.write_text(json.dumps({"drills": ["gone"]}))
    with pytest.raises(OSError):
        drillplan.read(f)
