# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""The rules, as numbers. Every threshold lives here once (kuhy, 2026-12-14)."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from types import MappingProxyType
from typing import Final

JUDGE_FROM: Final = date(2026, 12, 15)
"""The first day the gate locks: the plan's start date (drills.json)."""

RANK_CS2_GUARD: Final = 120
"""gatelock rank: the LAST lock, after leetcode-guard (125). kuhy: "the least
important, the last one to do in the queue" (``DOCS-lock-order.md``)."""

WORKDAYS: Final = frozenset({1, 2, 3})
"""Tue-Thu, a copy of ``freedays.WORKDAYS``: office days, the least asked."""
EDGE_DAYS: Final = frozenset({0, 4})
"""Mon and Fri: remote days."""
WEEKEND: Final = frozenset({5, 6})

QUOTA_MINUTES: Final = MappingProxyType({WORKDAYS: 40, EDGE_DAYS: 80, WEEKEND: 130})
"""Verified CS2 minutes a day. The tutor's 15/30/50 proportions, scaled to the
plan's 9 verifiable hours a week (drills + matches; demo review is not
verifiable): 3*40 + 2*80 + 2*130 = 540 min."""

BANK_FROM: Final = date(2026, 12, 17)
"""The first day whose minutes over its quota are banked for the days after (kuhy,
2026-12-17: "do drills that are scheduled for future ... grant me the time in future",
like book-guard's BANK_DATE and tutor's carry bank). Days before it bank nothing."""
BANK_CAP: Final = 540
"""The bank holds at most one week of quotas (3*40 + 2*80 + 2*130)."""

POLL_INTERVAL_MS: Final = 15_000
"""Backstop re-check while locked, in case an inotify event was missed."""
TICK_MS: Final = 500

PLAY_POLL_S: Final = 5.0
"""How often the corner strip re-reads the running session."""
NO_CS2_GRACE_S: Final = 90.0
"""CS2 may be gone this long (a crash, a restart) before the lock returns."""
LAUNCH_GRACE_S: Final = 300.0
"""From the start press to the drill map loaded (first launch compiles shaders)."""
MATCH_LAUNCH_GRACE_S: Final = 900.0
"""From the match press to a competitive map: the Premier queue can be slow."""
IDLE_GRACE_S: Final = 240.0
"""On the map with no new active minute for this long: the lock returns."""
OFF_MAP_GRACE_S: Final = 120.0
"""Was on the drill map, now elsewhere (menu, another map) this long: back."""
FOCUS_GRACE_S: Final = 120.0
"""CS2 not the focused window this long while on the map (alt-tabbed): back."""
SCORE_GRACE_S: Final = 300.0
"""Verified and waiting for the typed result in the coach app this long: back."""
SETUP_GRACE_S: Final = 300.0
"""The coach refused for a fix only the desktop allows (subscribe to a workshop
map, wait for its download, close a CS2 started without netcon): this long."""
SETUP_CODES: Final = frozenset({"subscribe", "downloading", "restart"})
MATCH: Final = "match"
"""The coach's session id for a Premier match (``coach.practice.MATCH``)."""

GAMES_FROM: Final = date(2026, 12, 19)
"""The first day the lock asks for game minutes apart (kuhy, 2026-12-18, "how do you
plan to enforce filling those 3 hours of games?", then "a + b please")."""
GAME_DUE: Final = MappingProxyType({6: 180})
"""Weekday -> the game minutes the plan week (Mon..Sun, kuhy 2026-12-19: "the week should
start from monday and finish at sunday") must hold by the end of that day: the plan's 3 h of
matches by Sunday, the week's last day, and nothing before it (kuhy, 2027-01-02: "Force me to
play ranked only on Sunday, before that lets not force me"). Game minutes are
ledger rows whose ``detail.drill`` is ``MATCH``: drills never pay them. A day asks at most
its own quota in games (``_games``)."""

LOCK_FROM_HOUR: Final = 9
"""No lock before 09:00 (the timer's first slot, like leetcode-guard)."""

COACH: Final = Path.home() / "src" / "cs2-coach"
COACH_PYTHON: Final = COACH / ".venv" / "bin" / "python"
COACH_TIMEOUT_S: Final = 20.0
LEDGER: Final = Path.home() / ".local" / "share" / "cs2_guard" / "ledger.json"
"""Written by cs2-coach (``coach.ledger``) when the game verifies a session."""


def quota_for(day: date) -> int:
    """Minutes ``day`` asks for."""
    weekday = day.weekday()
    return next(q for days, q in QUOTA_MINUTES.items() if weekday in days)
