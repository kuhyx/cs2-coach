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

from cs2_guard._constants import BANK_CAP, BANK_FROM, quota_for

_logger: Final = logging.getLogger(__name__)


class Day(TypedDict):
    """What one day asks and how much of it is still owed."""

    day: str
    asks: int
    minutes: int
    bank: int
    owed: int


def asks(day: date) -> int:
    """The minutes ``day`` asks: its quota, 0 on a free or sick day."""
    for pool in (freedays.is_free_day, sickdays.is_sick_day):
        try:
            if pool(day):
                return 0
        except (OSError, ValueError, KeyError, TypeError):
            _logger.exception("cannot read a day pool for %s: a normal day", day)
    return quota_for(day)


def balance(today: date, minutes: dict[str, int]) -> int:
    """The bank at the start of ``today``, from verified ``minutes`` per ISO day."""
    bank, day = 0, BANK_FROM
    while day < today:
        bank = min(BANK_CAP, max(0, bank + minutes.get(day.isoformat(), 0) - asks(day)))
        day += timedelta(days=1)
    return bank


def ahead(today: date, minutes: dict[str, int], days: int = 7) -> list[Day]:
    """``today`` and the days after it: what each asks and still owes (kuhy, 2026-12-17).

    The bank runs on past today with the minutes logged so far (nothing more played),
    so a day played ahead "for" Saturday shows only what the bank really pays it: the
    coach marks a day done only when this says it owes nothing.
    """
    out: list[Day] = []
    bank, day = balance(today, minutes), today
    for _ in range(days):
        own, asked = minutes.get(day.isoformat(), 0), asks(day)
        out.append(Day(day=day.isoformat(), asks=asked, minutes=own, bank=bank,
                       owed=max(0, asked - own - bank)))
        bank = min(BANK_CAP, max(0, bank + own - asked))
        day += timedelta(days=1)
    return out
