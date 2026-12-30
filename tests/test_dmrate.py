"""coach.dmrate (review 1797531901, idea 3): kills per opening, counter-strafed against released
stops, standing and moving ones, in the review line, on his console between maps and as an info check."""
from __future__ import annotations

import pytest

from coach import dmblock, dmconsole, dmdrill, dmhint, dmqueue, dmrate

BY = {"weapon_ak47": [9, 3, {"counter": 6, "release": 2, "moving": 1}], "weapon_knife": [1, 0, {"none": 1}]}


def shots(counter: int, release: int, moving: int, still: int = 0) -> list[tuple[float, str]]:
    return [(0.0, c) for c, n in (("counter", counter), ("release", release), ("moving", moving), ("still", still)) for _ in range(n)]


def test_count_keeps_kills_and_first_shots_by_opening() -> None:
    r = dmrate.count(BY, shots(20, 10, 5, 2))
    assert r == {"kills_by_opening": {"counter": 6, "release": 2, "still": 0, "moving": 1},
                 "shots_by_opening": {"counter": 20, "release": 10, "still": 2, "moving": 5},
                 "unmatched_pct": 10.0}
    assert dmrate.count(BY, []) == {}  # no input log: nothing judged
    assert (dmrate.rate(r, "counter"), dmrate.rate(r, "still"), dmrate.rate({}, "counter")) == (30.0, 0.0, None)


def test_the_lines() -> None:
    r = dmrate.count(BY, shots(16, 10, 0))
    assert dmrate.line(r) == "; kill rate per opening: counter 38 % (6/16), release 20 % (2/10), still -, moving -"
    assert dmrate.live(r) == "Kill rate: counter 38 %, release 20 %, still -, moving -"
    assert (dmrate.line({}), dmrate.live({})) == ("", None)


def test_standing_openings_show_their_kill_rate() -> None:  # idea 1798637763-4
    r = dmrate.count(BY, shots(11, 4, 2, 12))
    assert dmrate.line(r) == "; kill rate per opening: counter 54 % (6/11), release 50 % (2/4), still 0 % (0/12), moving 50 % (1/2)"
    assert dmrate.live(r) == "Kill rate: counter 54 %, release 50 %, still 0 %, moving 50 %"


def test_the_info_check_from_20_counter_openings() -> None:
    assert dmrate.check(dmrate.count(BY, shots(19, 10, 5))) is None
    assert dmrate.check(dmrate.count(BY, shots(20, 0, 5))) is None  # no released stop to compare
    c = dmrate.check(dmrate.count(BY, shots(20, 10, 5)))
    assert c == {"what": dmrate.CHECK, "value": 30.0, "limit": 20.0, "higher": True, "ok": None, "info": True}
    assert "counter-opening kill rate (%) 30.0 (info, target >= 20.0)" in dmdrill.report({"checks": [c]})


def test_the_strip_between_maps(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dmqueue, "start", lambda t, disconnect: None)
    a = {"drill": "dm", "started": 1000.0, "stage": "run"}
    ev = {"seen_map": True, "on_map": False, "menu": True, "cs2": True, "ok_time": False, "active_min": 44,
          "need_min": 72.0, "wins": [[1000, 3590]], "rules": dmrate.count(BY, shots(16, 10, 4))}
    assert dmhint.hint(a, ev, 3600.0) == dmhint.LOADING
    dmqueue._save("queued", 3620.0)
    assert dmhint.hint(a, ev, 3620.0) == dmhint.SEARCHING  # alone; the rest on his console
    assert dmconsole.LOG.read_text().endswith(f" Between maps: {dmblock.line(ev)} · Kill rate: counter 38 %, release 20 %, still -, moving 25 %\n")


def test_no_rates_with_over_15_pct_of_kills_not_matched() -> None:
    def rules(missed: int) -> dict:
        by = {"weapon_ak47": [20, 0, {"counter": 20 - missed, "none": missed}]}
        return dmrate.count(by, shots(20, 10, 5, 2))
    at, over = rules(3), rules(4)  # 15 % and 20 %
    assert at["unmatched_pct"] == 15.0 and dmrate.line(at) and dmrate.live(at) and dmrate.check(at)
    assert over["unmatched_pct"] == 20.0 and over["kills_by_opening"]["counter"] == 16
    assert (dmrate.line(over), dmrate.live(over), dmrate.check(over)) == ("", None, None)
