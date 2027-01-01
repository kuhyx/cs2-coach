"""The prefire course scored by life and by bot spot, not only by finished stage (coach.xhaircourse).

His session of 2026-12-30: 158 kills, no stage finished, so the score was one 0. The same log holds where every
bot stood when he killed it or it killed him. A life ends at his death (the course then restarts the stage, so a
bot's first hit is forgotten) or at a new round.

A spot is where bots stand: positions chained within SPOT_R flat and SPOT_Z in height. SPOT_R is 100, not the
idea's 60: at 60 u two of the 12 bots of Mirage's first stage split in two (his logs of 12-14 and 12-30; from 90
to 120 u every finished stage gives its 12), and the nearest two real spots are 137 u apart.

The drill's card names the two spots that cost him most (never the game screen), and the best life until a
stage is clean. It is worked out from CS2's log of the last session, once per session.
"""
from __future__ import annotations

import math
import statistics
from functools import lru_cache
from pathlib import Path

from coach import gamelog

SPOT_R, SPOT_Z = 100.0, 40.0
VOID_Z = -16000   # the course parks bots under the world; a hit there is no spot
SLACK = 1.5       # s: the log's clock has whole seconds
UNIT_M = 0.01905  # one game unit in metres
UP_M = 1          # from this many metres above or below him, the card says so


def _pos(g: tuple, i: int) -> tuple[int, int, int]:
    return int(g[i]), int(g[i + 1]), int(g[i + 2])


def _events(paths: list[Path], wins: list[tuple[float, float]]):
    """("hit"|"kill", bot, bot_pos, his_pos, headshot) of his, ("death", None, bot_pos, his_pos, False) by a bot,
    ("end", ...) for a death of another kind or a new round. bot_pos is None for "end"."""
    for p in paths:
        for ln in p.read_text(errors="replace").splitlines():
            if not (at := gamelog.line_time(ln)) or not any(a - SLACK <= at <= b + SLACK for a, b in wins):
                continue
            if k := gamelog._KILL.search(ln) or gamelog._ATTACK.search(ln):
                g = k.groups()
                me, him = not gamelog._is_bot(g[2], g[1]), not gamelog._is_bot(g[9], g[8])
                kind = "kill" if " killed " in ln else "hit"
                if me and not him:
                    head = "(headshot" in g[15] if kind == "kill" else g[15] == "head"
                    yield kind, f"{g[7]}<{g[8]}>", _pos(g, 11), _pos(g, 4), head
                elif him and not me and kind == "kill":
                    yield "death", None, _pos(g, 4), _pos(g, 11), False
            elif gamelog._ROUND in ln or ('committed suicide' in ln and "<[U:" in ln):
                yield "end", None, None, None, False


def _spots(marks: list[tuple]) -> list[list[tuple]]:
    """Marks (bot_pos, his_pos, what) chained into spots (single linkage)."""
    out: list[list[tuple]] = []
    for m in marks:
        x, y, z = m[0]
        near = [c for c in out if any(math.dist((x, y), q[0][:2]) <= SPOT_R and abs(z - q[0][2]) <= SPOT_Z for q in c)]
        new = [m]
        for c in near:
            new += c
            out.remove(c)
        out.append(new)
    return out


def _row(c: list[tuple]) -> dict:
    mid = [round(statistics.median(m[0][i] for m in c)) for i in range(3)]
    his = [statistics.median(m[1][i] for m in c) for i in range(3)]
    return {"pos": mid, "away_m": round(math.dist(mid[:2], his[:2]) * UNIT_M), "up_m": round((mid[2] - his[2]) * UNIT_M),
            **{k: sum(m[2] == k for m in c) for k in ("kills", "deaths", "body_first")}}


def read(paths: list[Path], wins: list[tuple[float, float]]) -> dict:
    """Lives (bots killed in each), the share of all kills whose first hit was on the head, and the spot table."""
    lives: list[int] = []
    first: dict[str, bool] = {}  # bot -> its first hit of this life was on the head
    marks: list[tuple] = []
    life = kills = heads = 0
    for kind, bot, there, here, head in _events(paths, wins):
        parked = there is not None and there[2] < VOID_Z
        if kind == "hit":
            if bot not in first and not parked:
                first[bot] = head
                if not head:
                    marks.append((there, here, "body_first"))
        elif kind == "kill":
            life, kills = life + 1, kills + 1
            heads += first.pop(bot, head)
            if not parked:
                marks.append((there, here, "kills"))
        else:
            if kind == "death":
                marks.append((there, here, "deaths"))
            if kind == "death" or life:
                lives.append(life)
            life, first = 0, {}
    if life:
        lives.append(life)
    spots = sorted((_row(c) for c in _spots(marks)), key=lambda s: (s["kills"] - s["deaths"], -s["deaths"]))
    return {"lives": len(lives), "best_life": max(lives, default=0),
            "life_median": statistics.median(lives) if lives else None,
            "head_first_pct": round(100 * heads / kills, 1) if kills else None, "spots": spots}


def _name(s: dict) -> str:
    h = s["up_m"]
    up = f", {abs(h)} m {'up' if h > 0 else 'down'}" if abs(h) >= UP_M else ""
    n, d = s["kills"], s["deaths"]
    return f"{s['away_m']} m away{up} ({n} kill{'' if n == 1 else 's'}, {d} death{'' if d == 1 else 's'})"


def sentence(d: dict, clean_yet: bool) -> str | None:
    """The card's one sentence for a session's detail; None with nothing to say."""
    worst = [_name(s) for s in d["spots"] if s["deaths"] > s["kills"]][:2]
    parts = [f"Your worst bot{'s' if len(worst) > 1 else ''}: " + " and ".join(worst)] if worst else []
    if not clean_yet and d["best_life"]:
        parts.append(f"best life {d['best_life']} bot{'' if d['best_life'] == 1 else 's'}")
    s = "; ".join(parts)
    return s[0].upper() + s[1:] + "." if s else None


@lru_cache(maxsize=8)
def _session(started: float, wins: tuple) -> dict:
    return read(gamelog.log_files(started - 60), list(wins))


def how(p: dict) -> dict:
    """The plan as served to the app: the course drill's sentence is about his last session on it, if any."""
    from coach import history  # late: history reads the drills

    for d in p.get("drills") or []:
        if d.get("metric") != "clean_stages":
            continue
        rows = [r for r in history.load() if r.get("drill") == d["id"] and (r.get("evidence") or {}).get("wins")]
        clean_yet = any(r["evidence"].get("score") for r in rows)
        for r in reversed(rows):
            got = _session(r["started"], tuple(map(tuple, r["evidence"]["wins"])))
            if got["lives"]:
                d["how"] = sentence(got, clean_yet) or d["how"]
                break
    return p
