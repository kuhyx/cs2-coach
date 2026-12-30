"""coach.rmactive: a spray minute is active only with a rifle spray while playing."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from coach import history, practice, rmgun
from coach import rmactive as A
from coach import rmladder as R
from coach import session_math as SM
from tests.test_rmladder import SPRAY, T0, inputs, result

AK, GLOCK = [[T0, "weapon_ak47"]], [[T0, "weapon_glock"]]


def hold(a: float, b: float) -> list[tuple[float, str, str]]:
    return [(T0 + a, "b+", "1"), (T0 + b, "b-", "1")]


def key(dt: float) -> list[tuple[float, str, str]]:
    return [(T0 + dt, "k+", "17")]


def base(**kw: object) -> dict:
    return {"need_min": 2, "seen_map": True, "ok_shots": True, "active_min": 9} | kw


def test_a_minute_needs_a_rifle_hold_of_1_s() -> None:
    evs = hold(5, 8) + key(70) + hold(130, 130.5) + hold(190, 191) + key(250) + hold(300, 302)
    ev = base(guns_t=AK + [[T0 + 280, "weapon_glock"]])
    assert A.mark(ev, evs, [(T0, T0 + 400)], []) == {int(T0 // 60) + m for m in (0, 3)}
    # 1: keys only; 2: a 0.5 s burst; 4: keys only; 5: the pistol's hold
    assert (ev["active_min"], ev["paused_min"], ev["paused_by"]) == (2, 4, {"menu": 0, "no_spray": 4})
    assert (ev["ok_time"], ev["verified"]) == (True, True)
    ev = base(need_min=3)
    assert A.mark(ev, evs, [(T0, T0 + 100)], []) and ev["active_min"] == 1  # unread gun: a rifle
    assert (ev["paused_min"], ev["ok_time"], ev["verified"]) == (1, False, False)
    ev = {}
    assert A.mark(ev, hold(5, 8), [(T0, T0 + 100)], [{"t": T0, "activity": "playing"}]) and ev["ok_time"]
    assert ev["verified"] is False  # never seen on the map
    assert A.mark(base(guns_t=GLOCK), hold(5, 8), [(T0, T0 + 100)], []) == set()


def test_the_menu_pauses_a_minute() -> None:
    ss = [{"t": T0, "activity": "playing"}, {"t": T0 + 62, "activity": "menu"}, {"t": T0 + 125},
          {"t": T0 + 150, "activity": "playing"}, {"t": T0 + 245, "activity": "textinput"},
          {"t": T0 + 250, "activity": "playing"}, {"t": T0 + 362, "activity": "menu"}]
    evs = hold(5, 8) + hold(70, 75) + hold(130, 133) + hold(200, 203) + hold(255, 258) + key(370)
    ev = base(guns_t=AK)
    act = A.mark(ev, evs, [(T0, T0 + 400)], ss)
    # 0 played; 1, 2: sprays in the menu; 3 played; 4 a spray after the chat; 6: the menu (keys only)
    assert sorted(m - int(T0 // 60) for m in act) == [0, 3, 4]
    assert (ev["active_min"], ev["paused_min"], ev["paused_by"]) == (3, 3, {"menu": 3, "no_spray": 0})
    assert A.act_at(A.acts(ss), T0 - 1) == "playing" and A.act_at(A.acts(ss), T0 + 130) == "menu"


def test_only_input_on_the_map_counts() -> None:
    ev = base(guns_t=AK)
    assert A.mark(ev, hold(5, 8) + hold(200, 203), [(T0, T0 + 100)], []) == {int(T0 // 60)}
    assert ev["paused_min"] == 0


def test_samples_read_the_running_session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(practice, "SAMPLES", tmp_path / "s.jsonl")
    (tmp_path / "s.jsonl").write_text('{"t": 1, "activity": "menu"}\n')
    assert A._samples() == [{"t": 1, "activity": "menu"}]


def test_credited_is_every_active_minute(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Minute 0: an AK spray on the ladder; 1: the same in the menu; 2: an M4A4 spray (off the
    ladder: its 100% is done, the AK's not); 3: the AK again, then a tap. Credited 3 (kuhy, 2026-12-30), 1 of
    them off the ladder, paused 1."""
    log = tmp_path / "s.log"
    log.write_text("\n".join(result(30, 30, 30) + result(90, 30, 30) + result(150, 30, 30) + result(185, 30, 30)))
    monkeypatch.setattr(R, "log_files", lambda since: [log])
    rmgun.PTR.write_text(json.dumps({"weapon_ak47": {"cleared": 24}, "weapon_m4a1": {"cleared": 30},
                                     "weapon_m4a1_silencer": {"cleared": 30}}))
    monkeypatch.setattr(A, "samples", lambda: [{"t": T0 + 62, "activity": "menu"}, {"t": T0 + 119, "activity": "playing"}])
    ins = [inputs(tmp_path / "i.csv.gz", [(27, 29.9), (87, 89.9), (147, 149.9), (182, 184.9), (200, 200.1)])]
    ev = base(guns_t=AK + [[T0 + 140, "weapon_m4a1"], [T0 + 180, "weapon_ak47"]], need_min=1)
    assert SM.score(SPRAY | {"score": "rungs"}, ins, [(T0, T0 + 230)], 230, ev) is not None
    assert (ev["active_min"], ev["off_ladder_min"]) == (3, {"m4a1 100%": 1})  # the M4A4's minute too
    assert (ev["paused_min"], ev["paused_by"]) == (1, {"menu": 1, "no_spray": 0})
    ev = base(guns_t=AK)
    ins = [inputs(tmp_path / "j.csv.gz", [(400, 400.1)])]
    assert SM.score(SPRAY | {"score": "rungs"}, ins, [(T0 + 360, T0 + 460)], 100, ev) == 84  # no spray printed: as saved
    assert (ev["active_min"], ev["paused_min"], ev["ok_time"]) == (0, 1, False)  # a tap only: paused


def test_history_keeps_the_paused_minutes() -> None:
    assert {"paused_min", "paused_by", "off_ladder_min"} <= set(history.KEEP)
