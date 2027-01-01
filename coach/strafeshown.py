"""Strafe drill: only clicks while the bot was there count as counter-strafes in the review (idea 1798650060-7,
StrafeDrill.Shown.cs).

The review of 1798650060 read 30.2 % counter-strafed from his key log, the drill 0 %. The plugin judges a shot only once
the bot has shown; the key log took every click on the map, also the ones at an empty wall while "Tap, click" was up
(the two fastest stops, 6 and 27 ms) and the ones between two reps. Now a rep's row says when its bot showed ("shown_t",
null: it never did) and, as before, when the rep ended ("t"), both unix times of this PC, as the key log's anchor. The
review's first_shots counts the first shots inside those spans; the rest is told apart as "before_he_showed" and is in no
share. A session played before this (a row without "shown_t") keeps its old number, and first_shots_note says so.

The gate, the session's score and the tracker read the plugin's own counter_pct (coach.strafedrill), which never held
such a shot: they do not change.
"""
from __future__ import annotations

from pathlib import Path

from coach import inputs, xhairdead

SLACK_S = 0.1  # the self-test: a rep's start is rounded, its row a little later
NEW = ("only first shots while the drill's bot was there (each row's shown_t to t); before_he_showed: the first shots "
       "outside, at no bot, in none of the shares")
OLD = ("no shown_t on its rows (an old session, or one with no rep): every first shot on the map, also the ones before the bot showed and "
       "between reps, so its counter_pct is not the drill's own")
EARLY = "a shot before the bot showed was counted apart (early_shots)"
TIMES = "every rep row says when its bot showed, between the rep's start and end (none: no shot was judged)"


def spans(rec: dict) -> list[tuple[float, float]] | None:
    """(the bot showed, the rep ended) of each rep it showed in; None if the rows do not say (all or some are old)."""
    reps = [r for r in rec.get("rows") or [] if "result" in r] if rec.get("drill") == "strafe" else []
    if not reps or any("shown_t" not in r for r in reps):
        return None
    return [(r["shown_t"], r["t"]) for r in reps if r["shown_t"] is not None]


def of(rec: dict, logs: list[Path], wins: list[tuple[float, float]], firsts: list[tuple[float, str]] | None = None,
       stops: dict[float, int] | None = None) -> dict | None:
    """The review's first_shots (inputs.analyze_log_window over `wins`, which fills `firsts` and `stops`); a strafe
    session with shown times: over its spans, plus "before_he_showed", the first shots in `wins` outside them."""
    live = spans(rec)
    if live is None:
        dead = xhairdead.of(rec)  # his clicks while dead on the prefire course are no first shots
        return inputs.analyze_log_window(logs, wins, firsts, stop_at=stops, **({} if dead is None else {"dead": dead}))
    every: list[tuple[float, str]] = []
    inputs.analyze_log_window(logs, wins, every)
    early = [c for u, c in every if not any(a <= u <= b for a, b in live)]
    got = inputs.analyze_log_window(logs, live, firsts, stop_at=stops)
    if not got and not early:
        return None
    return (got or {"first_shots": 0}) | {"before_he_showed": {"first_shots": len(early), "counter": early.count("counter")}}


def note(rec: dict) -> str | None:
    """What the strafe session's first_shots counts; None for another drill."""
    return None if rec.get("drill") != "strafe" else OLD if spans(rec) is None else NEW


def _timed(r: dict) -> bool:
    if r.get("shown_t") is None:
        return "shown_t" in r and r.get("speed") is None
    return r["t"] - r["secs"] - SLACK_S <= r["shown_t"] <= r["t"]


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The bot e2e's checks."""
    rs = [r for r in reps if "result" in r]
    return [(EARLY, any((r.get("early_shots") or 0) > 0 for r in rs)),
            (TIMES, any(r.get("shown_t") for r in rs) and all(_timed(r) for r in rs))]
