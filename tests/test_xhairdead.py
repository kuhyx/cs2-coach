"""coach.xhairdead: on the prefire course a click made while dead is no first shot (idea 1798657390-3)."""
from __future__ import annotations

import gzip

import pytest

from coach import inputs, strafeshown, xhairdead

T = 1000.0
A = {"drill": "xhair", "map": "de_mirage"}


def post(t: float, hp: int | None, deaths: int = 0, ammo: int = 30, me: bool = True) -> dict:
    return {"t": T + t, "map": "de_mirage", "me": me, "hp": hp, "deaths": deaths, "gun": "weapon_ak47",
            "ammo": ammo, "kills": 0}


def click(t: float) -> tuple[float, str, str]:
    return (T + t, "b+", "1")


# dead twice: his own post with health 0 at 10 s, the view on his killer at 20 s
POSTS = [post(0, 100), post(10, 0, 1), post(10.3, 100, 1),
         post(19, 100, 1), post(20, 100, 5, me=False), post(20.3, 100, 2)]
DEAD = [(T + 10, T + 10.3), (T + 20, T + 20.3)]


def test_spans_run_from_the_death_post_to_the_respawn():
    assert xhairdead.spans(A, POSTS, [], []) == DEAD


def test_a_click_just_before_the_death_post_that_did_not_fire_starts_the_span():
    clicks = [click(9.7), click(9.9), click(9.95), (T + 9.86, "b-", "1")]
    assert xhairdead.spans(A, POSTS, clicks, [])[0] == (T + 9.9, T + 10.3)  # 9.7 is too early


def test_a_click_that_fired_keeps_its_place():
    fired = [post(0, 100), post(9.95, 100, ammo=29), post(10, 0, 1), post(10.3, 100, 1)]
    assert xhairdead.spans(A, fired, [click(9.9)], []) == [(T + 10, T + 10.3)]
    assert xhairdead.spans(A, POSTS, [click(9.9)], [T + 9.97])[0] == (T + 10, T + 10.3)  # a kill followed


@pytest.fixture
def log(tmp_path, monkeypatch):
    """Clicks at 5 s (alive), 10.1 s (dead) and 15 s (alive)."""
    monkeypatch.setattr(inputs, "no_shot_windows", list)
    path = tmp_path / "x.csv.gz"
    with gzip.open(path, "wt") as f:
        f.write(f"# anchor unix={T} xtime=0\n5000,b+,1\n10100,b+,1\n15000,b+,1\n")
    return path


def test_judge_keeps_the_spans_and_the_count(log):
    got = xhairdead.judge(A, POSTS, [log], [click(10.1)], [(T, T + 30)], [])
    assert got == {"dead_t": [[T + 10, T + 10.3], [T + 20, T + 20.3]], "dead_clicks": 1}
    assert xhairdead.judge(A, POSTS, [], [], [(T, T + 30)], [])["dead_clicks"] == 0  # no key log
    assert xhairdead.judge({"drill": "dm"}, POSTS, [log], [], [], []) == {}


def test_the_review_leaves_them_out_of_first_shots_and_stills(log):
    rec = {"drill": "xhair", "evidence": {"dead_t": [[T + 10, T + 10.3]]}}
    firsts: list = []
    got = strafeshown.of(rec, [log], [(T, T + 30)], firsts)
    assert (got["first_shots"], got["dead_clicks"]) == (2, 1)
    assert [u for u, _ in firsts] == [T + 5, T + 15]  # coach.reviewframes picks its stills from these


def test_an_older_session_or_another_drill_reads_as_before(log):
    for rec in ({"drill": "xhair", "evidence": {}}, {"drill": "xhair"}, {"drill": "dm", "evidence": {"dead_t": []}}):
        assert xhairdead.of(rec) is None
    got = strafeshown.of({"drill": "xhair", "evidence": {}}, [log], [(T, T + 30)])
    assert got["first_shots"] == 3 and "dead_clicks" not in got
