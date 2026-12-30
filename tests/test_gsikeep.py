"""coach.gsikeep: the samples keep what changed and one post every KEEP_S, and the dead-click
verdict on them is the one on every post."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from coach import dmlate, gsikeep

AK = "weapon_ak47"


@pytest.fixture(autouse=True)
def _half_second(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gsikeep, "KEEP_S", 0.5)  # conftest keeps every post


def s(t: float, **more: object) -> dict:
    return {"t": t, "me": True, "gun": AK, "ammo": 30, "hp": 100, "money": 0} | more


def feed(path: Path, posts: list[dict], session: float = 1.0) -> list[float]:
    for p in posts:
        gsikeep.append(path, session, p)
    return [json.loads(x)["t"] for x in path.read_text().splitlines()]


def test_unchanged_posts_are_kept_every_half_second_only(tmp_path: Path) -> None:
    posts = [s(10 + i / 10, money=i) for i in range(12)]  # money alone is no change
    assert feed(tmp_path / "a", posts) == [10.0, 10.5, 11.0]


def test_a_change_keeps_the_post_left_out_before_it(tmp_path: Path) -> None:
    posts = [s(10.0), s(10.1), s(10.2), s(10.3, ammo=29), s(10.4, ammo=28), s(10.9, ammo=28)]
    assert feed(tmp_path / "a", posts) == [10.0, 10.2, 10.3, 10.4, 10.9]


def test_every_key_counts_as_a_change(tmp_path: Path) -> None:
    for n, key in enumerate(gsikeep.KEYS):
        assert feed(tmp_path / str(n), [s(10.0), s(10.1, **{key: "other"})]) == [10.0, 10.1]


def test_a_new_longest_wait_is_kept_and_no_other_wait(tmp_path: Path) -> None:
    waits = [0.0, 0.4, 0.4, 0.2, 0.9]
    posts = [s(10 + i / 10, wait=w, game_t=i) for i, w in enumerate(waits)]
    assert feed(tmp_path / "a", posts) == [10.0, 10.1, 10.4]


def test_a_new_session_or_file_starts_afresh(tmp_path: Path) -> None:
    path = tmp_path / "a"
    assert feed(path, [s(10.0), s(10.1)]) == [10.0]
    assert feed(path, [s(10.2)], session=2.0) == [10.0, 10.2]
    assert feed(tmp_path / "b", [s(10.3)], session=2.0) == [10.3]


def test_the_verdict_is_the_one_on_every_post(tmp_path: Path) -> None:
    death = s(10.5, me=False, gun=None, ammo=None)  # the click is at 10.1
    posts = [s(9.9), s(10.2), s(10.3), death]
    path = tmp_path / "a"
    assert feed(path, posts) == [9.9, 10.3, 10.5]
    kept = [json.loads(x) for x in path.read_text().splitlines()]
    assert dmlate.judge(10.1, 10.5, kept) == dmlate.judge(10.1, 10.5, posts) == "dry"
