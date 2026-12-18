"""coach.throwreview: no gun first shots for either grenade drill, the util drill's numbers and
frames from its rows (review 1797610889: first_shots said 73.3 % moving out of 135 on knife
swings and flash throws, and 6 of its frames showed the knife)."""
from __future__ import annotations

from pathlib import Path
from unittest import mock

from test_sessionreview import REC, T0, env  # noqa: F401  (the fixture)

from coach import drillframes as D
from coach import nadereview as N
from coach import sessionreview as S
from coach import throwreview as T


def row(spot: int, first: bool, useful: bool, speed: float = 245.0, air: bool = False, **k: object) -> dict:
    return {"t": T0 + 10 * spot, "spot": spot, "label": f"flash {spot}", "nade": "flashbang", "first": first,
            "hit": 3.0 if useful else 0.0, "self": 0.0, "useful": useful, "self_fail": False,
            "result": "useful" if useful else "wasted", "how": "burst", "try": 1,
            "release": {"speed": speed, "air": air, "duck": False}} | k


ROWS = [row(1, True, False, self_fail=True),
        row(2, True, True, 0.0),
        row(3, False, False, 230.0, True),
        row(4, True, True, 5.0, nade="molotov"),                       # its row comes when the fire is out
        row(5, True, False, release_t=T0 + 48.0),                      # a release time: its own frame
        row(6, False, True, how="gone"),                               # no burst
        row(7, True, False, release="junk", nade="hegrenade"),          # no release read
        {"event": "complete"}, "junk"]


def test_releases_counts_still_run_and_air_and_self_flashes() -> None:
    r = T.releases(ROWS)
    assert (r["throws"], r["releases"], r["still"], r["run"], r["air"]) == (7, 6, 2, 3, 1)
    assert (r["median_release_speed"], r["useful"], r["flashes"], r["self_fail_pct"]) == (238, 3, 5, 20.0)
    none = T.releases([])
    assert (none["throws"], none["median_release_speed"], none["self_fail_pct"]) == (0, None, None)


def test_events_take_each_throws_release_and_burst_wasted_first_throws_first() -> None:
    ev = T.events(ROWS)
    assert [round(e["u"] - T0, 2) for e in ev] == [9.7, 48.0, 49.7, 69.7, 29.7, 19.7]
    assert ev[0]["at"] == ("his screen at the burst, spot 1 (flash 1), try 1, flashbang, first: wasted, hit 0.0, "
                           "self 0.0, released at 245 u/s")
    assert ev[1]["at"].startswith("his crosshair 0.1 s before the release, spot 5")
    assert ev[4]["at"].endswith("released at 230 u/s in the air")
    assert "released" not in ev[3]["at"]  # the HE without a release read
    few = T.events(ROWS, 3)  # the wasted first throws' 4 frames do not fit: 2 of them, a throw's frames together
    assert [round(e["u"] - T0, 2) for e in few] == [9.7, 69.7, 29.7]


def test_grenade_drills_share_one_rule() -> None:
    assert (T.note("nades"), T.note("util"), T.note("spray"), T.note(None)) == (N.NOTE, T.UTIL_NOTE, None, None)
    assert T.brief("util", ROWS) == {"throws": T.releases(ROWS)} and T.brief("dm", ROWS) == {}
    p = D.plan({"drill": "util", "rows": ROWS[:-1], "evidence": {"deaths_t": [T0 + 1]}}, [])
    assert (p["evs"], p["deaths"], p["spread"]) == (T.events(ROWS), [T0 + 1], True)


def test_brief_reports_no_gun_first_shots_for_the_util_drill(env: Path) -> None:  # noqa: F811
    rec = REC | {"drill": "util", "rows": ROWS, "evidence": {"wins": [[T0, T0 + 99]]}}
    firsts: list = []
    with mock.patch.object(S.inputs, "analyze_log_window") as an:
        b = S.brief(rec, firsts)
    an.assert_not_called()  # so the frames carry no knife click either
    assert (b["first_shots"], b["first_shots_note"], firsts, b["throws"]) == (None, T.UTIL_NOTE, [], T.releases(ROWS))
