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
back in the pool (a recheck cut short with every rep counted changes nothing). A spot back after a recheck with a
lost rep, or a win body-first or on the move, comes first in its next session as "back" (came_back: why;
the plugin shows it on the spot's line in place of "last 3: - - -" until its first rep, and every row of it logs
"back_from_rest"), [1797684198-2]; it rests again only after the same 2 clean sessions in a row. A map with every spot retired is no session's (replay_maps), so the drill moves on to
another map of launch.maps with duels left. session.json's "plan" says what it took.
"""
from __future__ import annotations

from datetime import date, timedelta

POOL = 12             # spots a session plays (coach.setups.MAX_SPOTS, the pool before)
RETIRE_DAYS = 7
CLEAN_IN_A_ROW = 2    # clean sessions in a row that retire a spot
RECHECK_EVERY = 3     # every third session rechecks retired spots, at its end
RECHECK = 2           # how many
AWAY = {"timeout_afk", "bot_stuck", "off_script"}  # no try of the spot: he was away (a menu, AFK), the bot never came (coach.peekstuck) or the duel was off script (coach.peekoff)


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
    return len(mine) >= need and all(kept(r) for r in mine)


def kept(r: dict) -> bool:
    """A rep that counts toward a clean session: counted, and not a win with a held CZ trigger (it clears, rests no spot)."""
    return r.get("counted") is True and r.get("held_auto") is not True


def played(rows: list[dict], label: str) -> list[dict]:
    return [r for r in rows if r.get("label") == label and r.get("result") not in AWAY]


def rested(runs: list[tuple], day: object) -> str | None:
    """The day its retirement began, if the runs so far (oldest first) retired the spot and `day` is inside the 7 days."""
    last = runs[-CLEAN_IN_A_ROW:]
    if len(last) == CLEAN_IN_A_ROW and all(c for _, c, _ in last) and isinstance(last[-1][0], str) and isinstance(day, str):
        since = last[-1][0]
        if day < (date.fromisoformat(since) + timedelta(days=RETIRE_DAYS)).isoformat():
            return since
    return None


def runs(label: str, sessions: list[dict], mp: str, need: int) -> list[tuple]:
    """(date, clean, rows) of the map's sessions that played the spot, oldest first. A recheck of a rested spot
    cut short with every rep counted (fewer than `need`) is left out: it neither renews nor breaks the rest."""
    out: list[tuple] = []
    for s in sessions:
        if s.get("map") != mp or (c := clean(s["rows"], label, need)) is None:
            continue
        mine = played(s["rows"], label)
        if not c and all(kept(r) for r in mine) and rested(out, s["date"]):
            continue
        out.append((s["date"], c, mine))
    return out


def retired(labels: list[str], sessions: list[dict], mp: str, day: str, need: int) -> dict[str, str]:
    """label -> the day its retirement began (its last clean session), for the spots retired on `day`."""
    return {label: since for label in labels if (since := rested(runs(label, sessions, mp, need), day))}


def why(rows: list[dict]) -> str:
    """Why a recheck was not clean: its first rep that did not count."""
    r = next(r for r in rows if not kept(r))
    if not str(r.get("result")).startswith("won"):
        return "lost"
    if r.get("held_auto") is True and r.get("counted") is True:
        return "won with a held CZ trigger"
    if r.get("result") == "won_slow_trigger":
        return "won with a slow trigger"
    return "won on the move" if r.get("result") == "won_moving" or r.get("moving") else \
        "won body first" if r.get("head_first") is False else "won, not counted"


def came_back(labels: list[str], sessions: list[dict], mp: str, need: int) -> dict[str, str]:
    """label -> why, for the spots whose last session was a recheck that was not clean (rested before it):
    back in the pool, shown first. Its next session ends it, and 2 clean ones in a row rest it again."""
    out = {}
    for label in labels:
        rs = runs(label, sessions, mp, need)
        if rs and not rs[-1][1] and rested(rs[:-1], rs[-1][0]):
            out[label] = why(rs[-1][2])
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
    back = came_back([s["label"] for s in spots if s["label"] not in off], sessions, mp, need)
    free = [s for s in spots if s["label"] not in off and s["label"] not in back]
    pool = [s | {"back": back[s["label"]]} for s in spots if s["label"] in back] + free[:POOL - len(back)]
    due = (len(sessions) + 1) % RECHECK_EVERY == 0
    again = sorted((s for s in spots if s["label"] in off), key=lambda s: off[s["label"]])[:RECHECK] if due else []
    top = {s["label"] for s in spots[:POOL]}
    filled = [s["label"] for s in pool if s["label"] not in top]
    plan = {"pool": len(pool), "retired": sorted(off), "filled": filled, "recheck": [s["label"] for s in again]} | ({"back": back} if back else {})
    return pool + [s | {"recheck": True} for s in again], plan
