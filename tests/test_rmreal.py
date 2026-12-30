"""coach.rmreal: three full magazines at 100 % open a spray session and give its "real_speed"."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from test_rmladder import SPRAY, result, row

from coach import history
from coach import rmladder as R
from coach import rmnow as N
from coach import rmreal as E

PLAN = {"drills": [SPRAY]}
START = "3 sprays at 100%."
RUNG = "AK 75%: mode 3, dot 3, impacts on."
AT = {"ak47": 18, "m4a1": 24, "m4a1_silencer": 24}  # his pointers; the AK is due, the M4s' rungs are at 100 %


def spray(hit: int = 24, of: int = 30, gun: str | None = "ak47", bt: int | None = 100, hold: float | None = 3.27) -> dict:
    return row(gun, bt, hit, of) | {"hold_s": hold}


def walk(rs: list[dict], at: dict[str, int] = AT) -> dict:
    return R.walk(rs, at)


def said(rs: list[dict]) -> str:
    return N.live({"drill": "spray", "evidence": {"log": walk(rs)}}, PLAN)["rung"]


def test_the_line_is_up_until_the_third_full_magazine() -> None:
    assert E.line({}) == START
    assert said([spray(), spray()]) == START
    assert said([spray()] * 3) == RUNG
    w = walk([spray(12), spray(24), spray(31)])  # the map counts a hit too many now and then
    assert w["real"] == {"open": False, "speed": 22.0, "gun": "ak47"}


def test_short_sprays_and_other_guns_are_none_of_the_three() -> None:
    other = [spray(8, 15, hold=1.3), spray(gun="m4a1", hold=2.9), spray(gun=None), spray(9, 9, "glock")]
    w = walk([spray(), *other, spray()])
    assert (w["real"]["open"], w["real"]["speed"]) == (True, None)
    assert walk([spray(), *other, spray(), spray()])["real"]["speed"] == 24.0


def test_the_hold_tells_real_speed_even_when_the_bullet_time_reads_75() -> None:
    late = [spray(bt=75, hold=3.5) for _ in range(3)]  # let go 0.6 s after the last bullet
    assert walk(late)["real"]["speed"] == 24.0
    assert [x["bt"] for x in late] == [100] * 3


@pytest.mark.parametrize("moved", [spray(bt=75, hold=3.9), spray(bt=50, hold=6.1), spray(bt=50, hold=3.0),
                                   spray(gun="m4a1", bt=50, hold=5.6), spray(bt=50, hold=None)])
def test_a_slower_full_magazine_ends_the_opening_without_a_number(moved: dict) -> None:
    w = walk([spray(), moved, spray()])
    assert w["real"] == {"open": False, "speed": None, "gun": "ak47"}


def test_an_unread_hold_is_not_counted_and_ends_nothing() -> None:
    assert walk([spray(hold=None), spray(bt=None, hold=None)])["real"] == {"open": True, "speed": None, "gun": None}


def test_the_three_move_no_pointer_and_count_as_ladder_minutes() -> None:
    at = AT | {"ak47": 24}  # the AK's rung is at 100 % too
    rs = [spray(30), spray(0, 1) | {"off": 1}, spray(30), spray(30), spray(30)]
    w = walk(rs[:4], at)
    assert (w["cleared"], w["leave"], w["stuck"]) == (0, None, None)
    assert all(x["ladder"] and x["real"] for x in rs[:4] if x["of"] >= R.TAP)
    assert walk(rs, at)["cleared"] == 1  # the fourth one is the rung's
    low = [spray(30) for _ in range(3)]  # the rung at 75 %: not off the ladder either
    assert all(walk(low) and x["ladder"] for x in low)


def test_the_m4a1_s_is_scaled_to_thirty_and_a_finished_ladder_has_no_opening() -> None:
    rs = [spray(10, 20, "m4a1_silencer", hold=2.2) for _ in range(3)]
    w = walk(rs, {"ak47": 60, "m4a1": 60, "m4a1_silencer": 24})
    assert w["real"] == {"open": False, "speed": 15.0, "gun": "m4a1_silencer"}
    assert walk([spray()], dict.fromkeys(AT, R.PER))["real"]["open"] is False


def test_the_session_keeps_the_number_only_once_it_has_three() -> None:
    ev: dict = {"log": walk([spray()] * 2)}
    E.keep(ev)
    assert "real_speed" not in ev
    ev = {"log": walk([spray()] * 3)}
    E.keep(ev)
    assert (ev["real_speed"], ev["real_speed_gun"]) == (24.0, "ak47")
    assert {"real_speed", "real_speed_gun"} <= set(history.KEEP)


def rec(started: int, **ev: object) -> dict:
    return {"drill": "spray", "date": f"d{started}", "started": started, "evidence": ev}


def test_the_review_gets_it_beside_the_earlier_sessions(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    f = tmp_path / "history.jsonl"
    rows = [rec(1, real_speed=12.0, real_speed_gun="ak47"), rec(2), {"drill": "spray", "evidence": None},
            rec(3, real_speed=9.0) | {"drill": "dm"}, rec(9, real_speed=30.0)]
    f.write_text("".join(json.dumps(r) + "\n" for r in rows))
    monkeypatch.setattr(history, "HISTORY", f)
    got = E.brief(rec(5, real_speed=18.0, real_speed_gun="m4a1"))["real_speed"]
    assert got["this"] == {"date": "d5", "gun": "M4A4", "hits": 18.0}
    assert got["earlier"] == [{"date": "d1", "gun": "AK-47", "hits": 12.0}]
    assert E.brief(rec(5))["real_speed"]["this"]["hits"] is None
    assert E.brief(rec(0)) == {}  # an old session with nothing before it


def test_the_score_sets_it_from_the_logs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_rmladder import T0, inputs

    from coach import rmactive, rmgun, session_math

    log = tmp_path / "s.log"
    log.write_text("\n".join(result(30, 12, 30) + result(60, 15, 30) + result(90, 18, 30)))
    monkeypatch.setattr(R, "log_files", lambda since: [log])
    monkeypatch.setattr(rmactive, "samples", lambda: [])
    rmgun.PTR.write_text(json.dumps({f"weapon_{g}": {"cleared": c} for g, c in AT.items()}))
    ins = [inputs(tmp_path / "i.csv.gz", [(27, 29.9), (57, 59.9), (87, 89.9)])]
    ev = {"guns_t": [[T0, "weapon_ak47"]], "need_min": 1, "shots": 0, "kills": 0}
    assert session_math.score(SPRAY | {"score": "rungs"}, ins, [(T0, T0 + 120)], 120, ev) == sum(AT.values())
    assert (ev["real_speed"], ev["real_speed_gun"], ev["off_ladder_min"]) == (15.0, "ak47", {})
