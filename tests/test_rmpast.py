"""coach.rmpast: the spray ladder starts where his past sprays show, with no question (kuhy, 2026-12-30)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from test_rmladder import SPRAY, T0, inputs, result

from coach import history, rmgun, rmpast
from coach import practice as P
from coach import rmladder as R


def spray(gun: str, bt: int, clean: bool = True) -> dict:
    return {"gun": gun, "bt": bt, "clean": clean, "of": 30}


def test_a_gun_starts_at_its_highest_bullet_time_with_clean_sprays() -> None:
    rs = [spray("ak47", 25)] * 5 + [spray("ak47", 50)] * 3 + [spray("ak47", 75)] * 2 + [spray("ak47", 100, False)] * 9
    rs += [spray("m4a1", 10)] * 4 + [spray(None, 50)] * 4  # type: ignore[arg-type]  (a gun not read)
    assert rmpast.pointers(rs) == {"ak47": 12, "m4a1": 0, "m4a1_silencer": 0}


def test_the_first_load_reads_his_past_sessions_and_keeps_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    log = tmp_path / "s.log"
    log.write_text("\n".join(x for i in range(3) for x in result(30 + 40 * i, 30, 30, 30)))
    monkeypatch.setattr(R, "log_files", lambda since: [log])
    # 29 cycles of 0.1 s held 11.6 s: 25% bullet time
    ins = [inputs(tmp_path / "i.csv.gz", [(18.9 + 40 * i, 30.5 + 40 * i) for i in range(3)])]
    monkeypatch.setattr(P, "_input_logs", lambda since: ins)
    assert rmgun.load(SPRAY) == {"ak47": 0, "m4a1": 0, "m4a1_silencer": 0}  # no session yet
    assert not rmgun.PTR.exists()
    row = {"drill": SPRAY["id"], "map": "recoil_master",
           "evidence": {"wins": [[T0, T0 + 200]], "guns_t": [[T0, "weapon_ak47"]]}}
    history.HISTORY.write_text(json.dumps({"drill": "flow"}) + "\n" + json.dumps(row) + "\n")
    assert rmgun.load(SPRAY)["ak47"] == 6
    assert json.loads(rmgun.PTR.read_text())["weapon_ak47"]["next"] == "AK-47 25% mode 3, dot 3, impacts on"


def test_a_session_without_its_windows_or_its_log_moves_no_gun(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(R, "log_files", lambda since: [])
    past = [{"drill": SPRAY["id"], "map": "recoil_master", "evidence": ev}
            for ev in (None, {"wins": [[T0, T0 + 200]]})]  # an old row; one whose console log is gone
    history.HISTORY.write_text("".join(json.dumps(r) + "\n" for r in past))
    assert rmpast.start(SPRAY) is None
