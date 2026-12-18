# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""Game minutes: the plan's 3 h of matches a week, which drills cannot pay.

kuhy, 2026-12-18: "how do you plan to enforce filling those 3 hours of games?",
then "a + b please": (a) every ranked match the game reports pays the lock, (b)
the lock asks game minutes apart. A game minute is a signed ledger row of the
coach's ``match`` session (``detail.drill``), started from the lock or seen by
GSI on its own.

By the end of Saturday the plan week (Tue..Mon, 7-day steps from ``JUDGE_FROM``)
must hold ``GAME_DUE[5]`` game minutes, by Sunday and Monday ``GAME_DUE[6]``. A
day asks what its week still lacks, at most its own quota, so no day asks more
minutes than before, only which kind; a free or sick day asks none.
"""

from __future__ import annotations

from datetime import date, timedelta

from cs2_guard import _bank
from cs2_guard._constants import GAME_DUE, GAMES_FROM, JUDGE_FROM


def week_start(day: date) -> date:
    """The first day (a Tuesday) of ``day``'s plan week."""
    return day - timedelta(days=(day - JUDGE_FROM).days % 7)


def asks(day: date, games: dict[str, int]) -> int:
    """The game minutes ``day`` asks: its week's due by then less its earlier days' games."""
    due = GAME_DUE.get(day.weekday(), 0)
    if day < GAMES_FROM or not due:
        return 0
    quota = _bank.asks(day)
    first, earlier = week_start(day), 0
    while first < day:
        earlier += games.get(first.isoformat(), 0)
        first += timedelta(days=1)
    return min(quota, max(0, due - earlier))


def owed(day: date, games: dict[str, int]) -> int:
    """The game minutes ``day`` still wants (its ask less its own games)."""
    return max(0, asks(day, games) - games.get(day.isoformat(), 0))
