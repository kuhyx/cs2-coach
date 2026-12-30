"""coach.dmfollow (review 1797867452): every later press of an engagement named by the strip's speed
replay, "follow-up taps on the move %" in the score's rules, its review line, the session review and his
console between maps; no gate, nothing on screen."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

import pytest

from coach import dmblock, dmconsole, dmdrill, dmfollow, dmhint, dmqueue, dmshots
from coach import inputs as IN
from tests.test_dmdead import A, s
from tests.test_dmshots import log

# 100.0 + ms: a first shot on A, a tap still on A (moving), A let go, a tap 450 ms later (stopped);
# then a stopped first shot with a quick second tap, one burst outside the window, one in a no-shot window
LINES = ["0,k+,a,,", "400,b+,1,,", "700,b+,1,,", "750,k-,a,,", "1150,b+,1,,",
         "3000,b+,1,,", "3100,b+,1,,", "5000,b+,1,,", "5100,b+,1,,", "20000,b+,1,,", "20200,b+,1,,"]


def test_follow_up_taps_by_the_replayed_speed(tmp_path: Path) -> None:
    shots: list = []
    with mock.patch.object(IN, "no_shot_windows", return_value=[(104.9, 105.2)]):
        r = dmshots.first([log(tmp_path, LINES)], [(100.0, 110.0)], [], shots, {}, {})
    assert [c for _, c in shots] == ["moving", "still"]  # the follow-ups are no first shots
    assert (r["first_shots"], r["moving_pct"]) == (2, 50.0)
    assert (r["follow_ups"], r["follow_moving_pct"]) == (3, 33.3)  # 700 on A; 1150 and 3100 stopped


def test_no_follow_up_while_dead(tmp_path: Path) -> None:
    live = dmshots.replay([log(tmp_path, LINES[:3])], [(100.0, 110.0)], [{"t": 99.0, "me": True, "gun": "weapon_ak47"}, {"t": 100.5}], [(100.5, 200.0)])
    assert live.follow == [] and live.gone == []  # the first shot alive, its tap dead: none
    one = dmshots.first([log(tmp_path, LINES[:2])], [(100.0, 110.0)], [], [], {}, {})
    assert (one["follow_ups"], one["follow_moving_pct"]) == (0, None)


def test_taps_keep_and_the_lines() -> None:
    assert dmfollow.taps([(1000, True), (2000, False), (3000, True), (9000, True)], [(0.0, 5.0)], [(2.5, 3.5)]) == \
        {"follow_ups": 2, "follow_moving_pct": 50.0}
    rules = dmfollow.keep({"follow_ups": 853, "follow_moving_pct": 41.2})
    assert rules == {"follow_ups": 853, "follow_moving_pct": 41.2}
    assert dmfollow.keep({}) == {"follow_ups": 0, "follow_moving_pct": None}
    assert dmfollow.line(rules) == "; follow-up taps on the move 41.2 % (of 853, info)"
    assert dmfollow.live(rules) == " · Follow-up taps on the move 41 %"
    assert dmfollow.line({}) == dmfollow.live({}) == ""
    assert dmdrill.report({"rule": "tap"} | rules).endswith("; follow-up taps on the move 41.2 % (of 853, info)")


def test_judge_keeps_them_with_no_check(tmp_path: Path) -> None:
    (tmp_path / "dm.json").write_text(json.dumps({"rule": "tap", "guns": ["weapon_ak47"]}))
    with mock.patch.object(IN, "no_shot_windows", return_value=[]), \
            mock.patch.object(dmdrill.dmnokill, "first", lambda f, *a: f):  # a map of no kill is measured again (coach.dmnokill)
        r = dmdrill.judge(A | {"started": 99.0}, [s(99.0), s(110.0)], [log(tmp_path, LINES)], [], [(100.0, 110.0)], 600.0, tmp_path, tmp_path)["rules"]
    assert (r["follow_ups"], r["follow_moving_pct"]) == (4, 25.0)
    assert not any("follow" in c["what"] for c in r["checks"])  # info only, no gate


def test_his_console_between_maps(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dmqueue, "start", lambda t, disconnect: None)
    a = {"drill": "dm", "started": 1000.0, "stage": "run"}
    ev = {"seen_map": True, "on_map": False, "menu": True, "cs2": True, "ok_time": False, "active_min": 44,
          "need_min": 72.0, "wins": [[1000, 3590]], "rules": {"follow_ups": 853, "follow_moving_pct": 41.2}}
    assert dmhint.hint(a, ev, 3600.0) == dmhint.LOADING
    dmqueue._save("queued", 3620.0)
    assert dmhint.hint(a, ev, 3620.0) == dmhint.SEARCHING  # nothing new on the strip
    assert dmconsole.LOG.read_text().endswith(f" Between maps: {dmblock.line(ev)} · Follow-up taps on the move 41 %\n")
