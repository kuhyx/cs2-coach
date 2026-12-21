"""coach.dmwarmup: a flow's history row keeps its raw clean % and sync % beside its score
(review 1797611987, idea 4)."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from coach import dmwarmup as W
from coach import history

DAY = date.today().isoformat()


def test_a_flows_history_row_keeps_raw_clean_and_sync(tmp_path: Path) -> None:
    history.HISTORY.parent.mkdir(parents=True, exist_ok=True)
    history.HISTORY.write_text("")
    a = tmp_path / "active.json"
    a.write_text(json.dumps({"drill": "flow", "date": DAY, "started": 1.0, "server": None, "minutes": 5}))
    log = {"clean_pct": 61.7, "sync_pct": 100.0, "tap_pct": 2.5, "stops": 107}
    history.record(a, "logged", lambda a: {"verified": True, "score": 2.5, "log": log})
    history.record(a, "dropped", lambda a: 1 / 0)  # type: ignore[arg-type,return-value]
    rows = history.load()
    assert rows[0]["evidence"] == {"verified": True, "score": 2.5, "clean_pct": 61.7, "sync_pct": 100.0}
    assert rows[1]["evidence"] is None
    assert W.facts(None) == {"clean_pct": None, "sync_pct": None}
