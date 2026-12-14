# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""Today's verdict: locked until the day's verified CS2 minutes reach its quota.

Free and sick days never lock (the shared pools). A declared test hold stands
the gate down (``_standdown``). A ledger or key that cannot be read keeps the
day LOCKED (fail closed): deleting the ledger must not open the PC.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import logging
from pathlib import Path
from typing import Final

import freedays
import sickdays

from cs2_guard import _ledger, _standdown
from cs2_guard._constants import JUDGE_FROM, LEDGER, LOCK_FROM_HOUR, quota_for

_logger: Final = logging.getLogger(__name__)
KEY_FILE: Final = Path("/etc/workout-locker/hmac.key")


@dataclass(frozen=True)
class Verdict:
    """What the gate shows and whether it locks."""

    day: str
    locked: bool
    reason: str
    minutes: int = 0
    quota: int = 0
    held: bool = False


def local_today() -> datetime:
    return datetime.now().astimezone()


def decide(now: datetime | None = None, *, honor_hold: bool = True) -> Verdict:
    """The verdict for ``now``'s day. Never raises on a bad ledger (locks)."""
    now = now or local_today()
    day = now.date()
    iso = day.isoformat()
    quota = quota_for(day)
    if day < JUDGE_FROM:
        return Verdict(iso, locked=False, reason="before the plan starts", quota=quota)
    if now.hour < LOCK_FROM_HOUR:
        return Verdict(iso, locked=False, reason=f"before {LOCK_FROM_HOUR:02d}:00", quota=quota)
    for pool, reason in ((freedays.is_free_day, "free day"), (sickdays.is_sick_day, "sick day")):
        try:
            if pool(day):
                return Verdict(iso, locked=False, reason=reason, quota=quota)
        except (OSError, ValueError, KeyError, TypeError):
            _logger.exception("cannot read the %s pool: judging as a normal day", reason)
    if honor_hold and _standdown.active():
        return Verdict(iso, locked=False, reason=_standdown.HOLD_REASON, quota=quota, held=True)
    try:
        minutes = _ledger.minutes_on(day, LEDGER, KEY_FILE)
    except (OSError, ValueError, KeyError, TypeError):
        _logger.exception("cannot read the CS2 ledger: staying locked")
        return Verdict(iso, locked=True, reason="ledger unreadable", quota=quota)
    if minutes >= quota:
        return Verdict(iso, locked=False, reason="quota met", minutes=minutes, quota=quota)
    return Verdict(iso, locked=True, reason="minutes owed", minutes=minutes, quota=quota)
