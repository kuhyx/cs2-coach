# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""Ledger edge cases and the verdict's fail-closed corners (all on the test ledger)."""
from __future__ import annotations

from datetime import datetime, timedelta
import json

import pytest

from cs2_guard import _ledger, _verdict
from cs2_guard._verdict import decide
from cs2_guard.tests.conftest import KEY, NOON, World, row

REAL_LOCAL_TODAY = _verdict.local_today  # conftest pins it to NOON in every test
DAY = NOON.date()


def test_an_empty_key_cannot_check(world: World, tmp_path) -> None:
    key = tmp_path / "empty.key"
    key.write_bytes(b"  \n")
    with pytest.raises(ValueError, match="empty key"):
        _ledger.verified_rows(world.ledger, key)


def test_a_missing_ledger_is_no_minutes(world: World, tmp_path) -> None:
    key = tmp_path / "k"
    key.write_bytes(KEY)
    assert _ledger.minutes_on(DAY, world.ledger, key) == 0


def test_only_signed_credit_rows_count(world: World, tmp_path) -> None:
    key = tmp_path / "k"
    key.write_bytes(KEY + b"\n")  # a trailing newline is not part of the key
    other = row(DAY, 30, "o")
    other["kind"] = "debit"
    other["hmac"] = _ledger.signature(other, KEY)
    unsigned = row(DAY, 30, "u")
    del unsigned["hmac"]
    good = row(DAY, 10, "g")
    world.ledger.write_text(json.dumps({"entries": ["junk", other, unsigned, good]}))
    assert _ledger.verified_rows(world.ledger, key) == [good]


def test_a_row_counted_once_and_bad_minutes_ignored(world: World, tmp_path) -> None:
    key = tmp_path / "k"
    key.write_bytes(KEY)
    dup = row(DAY, 10, "same")
    zero = row(DAY, 0, "zero")
    text = row(DAY, 0, "text")
    text["detail"] = {"active_min": "30"}
    text["hmac"] = _ledger.signature(text, KEY)
    nodetail = row(DAY, 0, "nodetail")
    nodetail["detail"] = "30 min"
    nodetail["hmac"] = _ledger.signature(nodetail, KEY)
    world.ledger.write_text(json.dumps({"entries": [dup, dup, zero, text, nodetail,
                                                    row(DAY, 5, "more")]}))
    assert _ledger.minutes_on(DAY, world.ledger, key) == 15


def test_local_today_is_the_aware_local_now() -> None:
    now = REAL_LOCAL_TODAY()
    assert now.tzinfo is not None
    assert abs(now - datetime.now().astimezone()) < timedelta(seconds=5)


@pytest.mark.parametrize("pool", ["freedays.is_free_day", "sickdays.is_sick_day"])
def test_an_unreadable_pool_judges_a_normal_day(monkeypatch, caplog, pool: str) -> None:
    def broken(day, **_k) -> bool:
        raise OSError("pool gone")

    monkeypatch.setattr(pool, broken)
    v = decide()
    assert v.locked and v.reason == "minutes owed"
    assert "judging as a normal day" in caplog.text


def test_a_broken_ledger_shape_stays_locked(world: World) -> None:
    world.ledger.write_text(json.dumps({"no entries": []}))
    assert decide().reason == "ledger unreadable"


def test_a_void_row_takes_minutes_back(world: World, tmp_path) -> None:
    """cs2-coach voids a live "match" Valve's match list never had (coach.gamecredit)."""
    key = tmp_path / "k"
    key.write_bytes(KEY)
    void = row(DAY, 25, "void:m", drill="match")
    void["kind"] = "void"
    void["hmac"] = _ledger.signature(void, KEY)
    world.ledger.write_text(json.dumps({"entries": [row(DAY, 20, "m", drill="match"), row(DAY, 9, "s"), void]}))
    assert _ledger.minutes_by_day(world.ledger, key, "match") == {DAY.isoformat(): 0}  # never below 0
    assert _ledger.minutes_on(DAY, world.ledger, key) == 4
