"""coach.phoneminutes: what an answer pays, the lock's signed rows, the plan's count, POST /api/phone."""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from coach import gui_data, history, ledger, phoneminutes as pm

T0 = datetime(2026, 12, 29, 12, 0).timestamp()


def say(at: float, right: bool = True, s: float = 60, drill: str = "phone_economy", **more: object) -> float:
    return pm.answer({"drill": drill, "right": right, "at": T0 + at, "s": s, **more}, now=T0 + 9e5)["paid_s"]


@pytest.fixture
def key() -> None:
    ledger.KEY_FILE.write_bytes(b"k")


def test_an_answer_pays_its_time_once_and_capped() -> None:
    assert say(100, s=8) == 8
    assert say(105, s=8) == 5  # 3 s of it were paid already
    assert say(400, s=300) == pm.CAP_S  # the phone lay there
    assert say(390, s=5) == 0  # late, from another device: that time is paid
    assert say(500, s=-3) == 0
    assert say(600, s=9, uid="a") == 9
    assert say(700, s=9, uid="a") == 0  # sent twice


def test_guessing_stops_the_clock_until_a_right_answer() -> None:
    assert [say(20 * i, right=False, s=5) for i in range(1, 5)] == [5, 5, 0, 0]
    assert say(200, s=5) == 5
    assert say(220, right=False, s=5) == 5


def test_whole_minutes_are_signed_for_the_lock_and_counted_in_the_plan(key: None) -> None:
    for i in range(1, 8):  # 140 s
        say(20 * i, s=20, drill="strafe", **{"for": "2026-12-30"})
    rows = ledger.signed()
    assert [(r["day"], r["detail"]["active_min"], r["detail"]["for"]) for r in rows] == [
        ("2026-12-29", 1, "2026-12-30"), ("2026-12-29", 1, "2026-12-30")]
    assert rows[0]["detail"]["drill"] == "strafe" and rows[0]["detail"]["short"] is True
    assert pm.played() == {"2026-12-30": {"strafe": 2}} == history.played()
    assert ledger.done("2026-12-29") == set()  # minutes only, no drill done
    assert history.played(history.HISTORY) == {}  # one file asked: its sessions alone


def test_minutes_that_could_not_be_signed_are_paid_later() -> None:
    for i in range(1, 7):
        say(20 * i, s=20)
    assert pm.played() == {}
    ledger.KEY_FILE.write_bytes(b"k")
    say(140, s=20)
    assert pm.played() == {"2026-12-29": {"phone_economy": 2}}
    # the row is there but the count was lost (a crash between the two): counted, not signed again
    d = pm.load() | {"paid": {}}
    pm.FILE.write_text(json.dumps(d))
    say(141, s=1)
    assert pm.played() == {"2026-12-29": {"phone_economy": 2}} and len(ledger.signed()) == 1


@pytest.mark.parametrize("want", ["2026-12-28", "2026-12-29", "2027-01-05", "soon", None])
def test_only_the_days_offered_are_played_ahead(want: object) -> None:
    say(20, **{"for": want})
    assert list(pm.load()["secs"]) == ["2026-12-29|2026-12-29|phone_economy"]


def test_never_from_the_future(tmp_path: Path) -> None:
    pm.answer({"drill": "strafe", "right": True, "at": T0 + timedelta(days=3).total_seconds(), "s": 5}, now=T0)
    assert pm.load()["last"] == T0
    pm.FILE.write_text("[broken")
    assert pm.load()["secs"] == {}


@pytest.mark.parametrize("bad", [
    {"drill": "dm"}, {"drill": "xhair"}, {"right": "yes"}, {"at": None}, {"s": True}])
def test_bad_answers_are_refused(bad: dict) -> None:
    body = {"drill": "strafe", "right": True, "at": T0, "s": 4}
    gui_data.apply("phone", body)
    with pytest.raises(gui_data.BadRequest):
        gui_data.apply("phone", body | bad)


def test_the_answers_kept_offline_come_as_one_batch() -> None:
    one = {"drill": "phone_economy", "right": True, "s": 9}
    kept = [one | {"at": T0 + 20, "uid": "a"}, {"drill": "?"}, 7, one | {"at": T0 + 40, "uid": "b"}]
    assert pm.answers({"answers": kept}, now=T0 + 99) == {"paid_s": 18}
    assert pm.answers({"answers": kept}, now=T0 + 99) == {"paid_s": 0}  # sent twice
    assert pm.answers(one | {"at": T0 + 60}, now=T0 + 99) == {"paid_s": 9}
