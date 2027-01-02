# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""Game minutes: the plan's 3 h of matches a week, which drills cannot pay.

kuhy, 2026-12-18: "how do you plan to enforce filling those 3 hours of games?",
then "a + b please": (a) every ranked match the game reports pays the lock, (b)
the lock asks game minutes apart. A game minute is a signed ledger row of the
coach's ``match`` session (``detail.drill``), started from the lock or seen by
GSI on its own.

By the end of Sunday the plan week (Mon..Sun, kuhy 2026-12-19: "the week should start from
monday and finish at sunday") must hold ``GAME_DUE[6]`` game minutes; no day before it asks any
(kuhy, 2027-01-02: "Force me to play ranked only on Sunday, before that lets not force me"), but
a match played earlier in the week still counts. Sunday asks what its week still lacks, at most
its own quota, so it asks no more minutes than before, only which kind; a free or sick day asks none.

While a drill in play has not passed its gate the week holds only ``_drills.week_cap``
(60 min), by Sunday too (kuhy, 2026-12-19: "are you sure we
should have a total of 3hr of games a week? I still did not master ... all peek
drills", then "60 minutes").

Surplus carries over (kuhy, 2026-12-21: "any extra time should transfer to next week, and if it
fills the next week fully the next week and so on"): the minutes a week holds beyond its own
requirement (its Sunday due) lower the next week's dues, and what they do not use up goes on to
the week after (``carry``).
"""

from __future__ import annotations

from datetime import date, timedelta
import logging
from typing import Final

from cs2_guard import _bank, _drills
from cs2_guard._constants import GAME_DUE, GAMES_FROM

_logger: Final = logging.getLogger(__name__)


def week_start(day: date) -> date:
    """The first day (a Monday) of ``day``'s plan week; the lock judges nothing before ``JUDGE_FROM``."""
    return day - timedelta(days=day.weekday())


def due(day: date) -> int:
    """The game minutes ``day``'s week must hold by its end: ``GAME_DUE``, scaled to the week's
    cap while a gate is open. The coach's files unreadable: the full due (fail closed)."""
    full = GAME_DUE.get(day.weekday(), 0)
    try:
        cap = _drills.week_cap(day) if full else None
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ImportError):
        _logger.exception("cannot read the drill gates: the full game minutes")
        cap = None
    return full if cap is None else min(full, full * cap // max(GAME_DUE.values()))


def carry(day: date, games: dict[str, int]) -> int:
    """The game minutes carried into ``day``'s week: each earlier week (from ``GAMES_FROM``'s)
    passes on what it held plus what it was carried, less its own Sunday due."""
    left, first = 0, week_start(GAMES_FROM)
    while first < week_start(day):
        played = sum(games.get((first + timedelta(days=k)).isoformat(), 0) for k in range(7))
        left = max(0, left + played - due(first + timedelta(days=6)))
        first += timedelta(days=7)
    return left


def asks(day: date, games: dict[str, int]) -> int:
    """The game minutes ``day`` asks: its week's due by then, less what earlier weeks carried in,
    less its earlier days' games."""
    due_by = due(day)
    if due_by:
        due_by = max(0, due_by - carry(day, games))
    if day < GAMES_FROM or not due_by:
        return 0
    quota = _bank.asks(day)
    first, earlier = week_start(day), 0
    while first < day:
        earlier += games.get(first.isoformat(), 0)
        first += timedelta(days=1)
    return min(quota, max(0, due_by - earlier))


def owed(day: date, games: dict[str, int]) -> int:
    """The game minutes ``day`` still wants (its ask less its own games)."""
    return max(0, asks(day, games) - games.get(day.isoformat(), 0))
