# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""The minutes bank: drills done ahead pay the days ahead.

kuhy, 2026-12-17: "I would like to be able to do drills that are scheduled for
future, doing them so should grant me the time/credits in future automatically"
(like book-guard's bank and tutor's carry). Derived from the signed ledger on
every call, never stored, so nothing can drift or be edited.

From ``BANK_FROM``, day by day in order: a day's verified minutes over its quota
go into the bank, a day short of its quota draws the rest from it, and the
balance stays within 0..``BANK_CAP``. A free or sick day asks 0, so all its
minutes are banked. Today's quota is paid by today's own minutes first, then by
the bank as it stood at midnight.
"""

from __future__ import annotations

from datetime import date, timedelta
import logging
from typing import Final, TypedDict

import freedays
import sickdays

from cs2_guard import _drills
from cs2_guard._constants import BANK_CAP, BANK_FROM

_logger: Final = logging.getLogger(__name__)


class Day(TypedDict):
    """What one day asks and how much of it is still owed."""

    day: str
    asks: int
    minutes: int
    bank: int
    owed: int
    """Minutes still wanted, at least its game minutes owed."""
    games_asks: int
    games_owed: int
    games_carry: int
    """Game minutes earlier weeks held beyond their hours, carried into this day's week (``_games.carry``)."""
    drills_left: int
    """Drill minutes still wanted from this day to its week's Sunday, the bank and the week's games off them."""


def asks(day: date) -> int:
    """The minutes ``day`` asks: its quota, 0 on a free or sick day."""
    for pool in (freedays.is_free_day, sickdays.is_sick_day):
        try:
            if pool(day):
                return 0
        except (OSError, ValueError, KeyError, TypeError):
            _logger.exception("cannot read a day pool for %s: a normal day", day)
    return _drills.quota(day)


def balance(today: date, minutes: dict[str, int]) -> int:
    """The bank at the start of ``today``, from verified ``minutes`` per ISO day."""
    bank, day = 0, BANK_FROM
    while day < today:
        bank = min(BANK_CAP, max(0, bank + minutes.get(day.isoformat(), 0) - asks(day)))
        day += timedelta(days=1)
    return bank


def ahead(today: date, minutes: dict[str, int], days: int = 7,
          games: dict[str, int] | None = None) -> list[Day]:
    """``today`` and the days after it: what each asks and still owes (kuhy, 2026-12-17).

    The bank runs on past today with the minutes logged so far (nothing more played),
    so a day played ahead "for" Saturday shows only what the bank really pays it: the
    coach marks a day done only when this says it owes nothing. ``drills_left``: the one count the
    coach's week card and its days ahead add up to (kuhy, 2026-12-30: "thats 323 minutes ... but
    8.6 - 1.9 is 6.7 (!!!)": the card left out what the bank had paid).
    """
    from cs2_guard import _games  # noqa: PLC0415  (_games reads asks from here)

    out: list[Day] = []
    short: list[int] = []
    bank, day, games = balance(today, minutes), today, games or {}
    last = today + timedelta(days=days - 1)
    while day <= last + timedelta(days=6 - last.weekday()):  # to the last day's Sunday
        own, asked = minutes.get(day.isoformat(), 0), asks(day)
        game_owed = _games.owed(day, games)
        out.append(Day(day=day.isoformat(), asks=asked, minutes=own, bank=bank,
                       owed=max(game_owed, asked - own - bank),
                       games_asks=_games.asks(day, games), games_owed=game_owed,
                       games_carry=_games.carry(day, games), drills_left=0))
        short.append(max(0, asked - own - bank))
        bank = min(BANK_CAP, max(0, bank + own - asked))
        day += timedelta(days=1)
    left = 0
    for row, gap in zip(reversed(out), reversed(short), strict=True):
        if date.fromisoformat(row["day"]).weekday() == 6:  # noqa: PLR2004  (a Sunday: its week's games)
            left = -row["games_owed"]
        left += gap
        row["drills_left"] = max(0, left)
    return out[:days]
