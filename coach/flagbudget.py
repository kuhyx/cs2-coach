"""How many moments of a match to flag: a budget per plan week, sized to the week's review time
(plan reports/review-plan-2026-12-19.md, R1: his 21 round reviews took 1694 s, 81 s each; 3
matches x 7 flags went 3 min past the week's 25 min, and a game week of about 10 matches at 7
flags each would ask 94 min).

    budget = floor(the plan week's review_h x 3600 / his mean review seconds)
             (data/tracker.json reviews' "seconds"; MEAN_S until MIN_REVIEWS of them exist)
    share  = max(MIN_SHARE, budget / the week's expected matches)
             (coach.weekhours.games_h, the gates' cap included, at MATCH_MIN a match)
    n      = min(matchflags.FLAGS, the budget left this week, share)

The budget left: the budget less the flags the matches played earlier in the same Mon..Sun plan
week hold (their reports' flagged_rounds; played: the demo's mtime, as gui_data.state). A match
analyzed again (a newer analyze) keeps at least the flags its report holds: he may have reviewed
them already.
"""
from __future__ import annotations

import json
import math
import time
from datetime import date
from pathlib import Path

from coach import matchflags, weekhours
from coach.matchflags import FLAGS

MEAN_S = 80          # one flag's review time until he has MIN_REVIEWS reviews
MIN_REVIEWS = 10
MATCH_MIN = 40       # minutes a match, for the week's expected matches
MIN_SHARE = 2


def mean_s(reviews: list[dict]) -> float:
    """His mean review seconds (MEAN_S until MIN_REVIEWS reviews with a time exist)."""
    secs = [r["seconds"] for r in reviews if isinstance(r.get("seconds"), (int, float)) and r["seconds"] > 0]
    return sum(secs) / len(secs) if len(secs) >= MIN_REVIEWS else MEAN_S


def per_week(plan: dict, day: date, reviews: list[dict]) -> int:
    """The flags `day`'s plan week has time to review."""
    return math.floor(float(weekhours.week(plan, day).get("review_h", 0)) * 3600 / mean_s(reviews))


def expected(games_h: float) -> float:
    """The matches `games_h` hours of games come to."""
    return games_h * 60 / MATCH_MIN


def share(budget: int, matches: float) -> int:
    """One match's part of the week's budget (FLAGS when the week asks no games)."""
    return max(MIN_SHARE, math.floor(budget / matches)) if matches > 0 else FLAGS


def for_match(budget: int, part: int, used: int) -> int:
    """This match's flags: FLAGS at most, its share, and no more than the week has left."""
    return max(0, min(FLAGS, budget - used, part))


def _held(report: Path) -> int:
    try:
        return len(json.loads(report.read_text()).get("flagged_rounds") or [])
    except (OSError, ValueError):
        return 0


def played(report: Path, demos: Path) -> float:
    """When a report's match was played: its demo's mtime, else the report's (as gui_data.state)."""
    dem = demos / f"{report.stem}.dem"
    return (dem if dem.exists() else report).stat().st_mtime


def used(plan: dict, stem: str, when: float, folder: Path, demos: Path) -> int:
    """The flags the matches played before `when` in its plan week hold."""
    first = weekhours.week_start(plan, date.fromtimestamp(when))
    out = 0
    for p in folder.glob("*.json") if folder.exists() else []:
        t = played(p, demos)
        if (t, p.stem) < (when, stem) and weekhours.week_start(plan, date.fromtimestamp(t)) == first:
            out += _held(p)
    return out


def budget(demo: Path, folder: Path | None = None) -> dict:
    """This match's flags: {"n", "week", "share", "left", "mean_s"} from his tracker and plan; the
    week's other reports in `folder` (default matchflags.MATCHES), their demos next to `demo`."""
    from coach import gui_data  # it imports half the coach
    plan, t = gui_data.plan(), gui_data.load_tracker()
    when = demo.stat().st_mtime if demo.exists() else time.time()
    day = date.fromtimestamp(when)
    reviews = t.get("reviews") or []
    week = per_week(plan, day, reviews)
    part = share(week, expected(weekhours.games_h(plan, t["sessions"], day)))
    folder = folder or matchflags.MATCHES
    spent = used(plan, demo.stem, when, folder, demo.parent)
    n = max(for_match(week, part, spent), _held(folder / f"{demo.stem}.json"))
    return {"n": n, "week": week, "share": part, "left": max(0, week - spent), "mean_s": round(mean_s(reviews), 1)}
