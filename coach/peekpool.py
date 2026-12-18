"""The peek drill's pool: which of a map's lost duels a session plays (coach.peekreplay.session).

Review 1797597201: he cleared all 12 Dust2 spots in about 4 minutes, 6 of them won head first every
time; replaying them the next day is mostly memory. data/peeks/replay_<map>.json now holds every traced
duel of the map (most deaths first, then the most recent; coach.setups), and a session takes the first
POOL of them that are not retired. A spot is retired for RETIRE_DAYS days once it was "clean" in
CLEAN_IN_A_ROW sessions in a row (its own last ones, from coach.history; a crashed one is
left out): cleared, WINS_NEEDED counted wins, and every rep of it counted (no loss, no timeout, no
body-first or moving win, no hinted one; a rep he was away for is none), so cleared at its WINS_NEEDED-th rep
by the recent record (its "cleared_after", coach.peekrecent). His next lost duels take the
free slots. Every RECHECK_EVERY-th session (of his peek sessions with reps) ends with RECHECK retired spots
of the map, the longest retired first ("recheck"): clean again, it stays retired 7 more days; else it is
back in the pool. A map with every spot retired is no session's (replay_maps), so the drill moves on to
another map of launch.maps with duels left. session.json's "plan" says what it took.
"""
from __future__ import annotations

from datetime import date, timedelta

POOL = 12             # spots a session plays (coach.setups.MAX_SPOTS, the pool before)
RETIRE_DAYS = 7
CLEAN_IN_A_ROW = 2    # clean sessions in a row that retire a spot
RECHECK_EVERY = 3     # every third session rechecks retired spots, at its end
RECHECK = 2           # how many
AWAY = {"timeout_afk"}  # a rep he was away for (a menu, AFK): coach.peekreplay.AWAY


def past(drill: str = "peeks") -> list[dict]:
    """His earlier sessions of the drill with reps, oldest first: {"date", "map", "rows"}."""
    from coach import history  # here: coach.history imports drills that import coach.peekreplay
    return [{"date": h.get("date"), "map": h.get("map"), "rows": reps}
            for h in history.load() if h.get("drill") == drill and h.get("why") != "crashed"
            and (reps := [r for r in h.get("rows") or [] if isinstance(r, dict) and "result" in r])]


def clean(rows: list[dict], label: str, need: int) -> bool | None:
    """Spot `label` in one session's rows: cleared with every rep counted (None: not played there)."""
    mine = [r for r in rows if r.get("label") == label and r.get("result") not in AWAY]
    if not mine:
        return None
    return len(mine) >= need and all(r.get("counted") is True for r in mine)


def retired(labels: list[str], sessions: list[dict], mp: str, day: str, need: int) -> dict[str, str]:
    """label -> the day its retirement began (its last clean session), for the spots retired on `day`."""
    out = {}
    for label in labels:
        runs = [(s["date"], c) for s in sessions if s.get("map") == mp
                and (c := clean(s["rows"], label, need)) is not None][-CLEAN_IN_A_ROW:]
        if len(runs) == CLEAN_IN_A_ROW and all(c for _, c in runs) and isinstance(runs[-1][0], str):
            since = runs[-1][0]
            if day < (date.fromisoformat(since) + timedelta(days=RETIRE_DAYS)).isoformat():
                out[label] = since
    return out


def live(spots: list[dict], mp: str, need: int, sessions: list[dict] | None = None, day: str | None = None) -> bool:
    """Some spot of the map is not retired (else no session goes there)."""
    return bool(pick(spots, mp, need, sessions, day)[1]["pool"])


def pick(spots: list[dict], mp: str, need: int, sessions: list[dict] | None = None,
         day: str | None = None) -> tuple[list[dict], dict]:
    """The session's spots (the pool, then any recheck ones, marked "recheck") and its plan."""
    sessions = past() if sessions is None else sessions
    day = day or date.today().isoformat()
    off = retired([s["label"] for s in spots], sessions, mp, day, need)
    pool = [s for s in spots if s["label"] not in off][:POOL]
    due = (len(sessions) + 1) % RECHECK_EVERY == 0
    again = sorted((s for s in spots if s["label"] in off), key=lambda s: off[s["label"]])[:RECHECK] if due else []
    top = {s["label"] for s in spots[:POOL]}
    filled = [s["label"] for s in pool if s["label"] not in top]
    plan = {"pool": len(pool), "retired": sorted(off), "filled": filled, "recheck": [s["label"] for s in again]}
    return pool + [s | {"recheck": True} for s in again], plan
