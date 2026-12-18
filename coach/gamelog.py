"""Drill scores from CS2's own server log (no typing).

The drill cfgs turn the log on (`log on`, `mp_logdetail 3`, `sv_logflush 1`), so
the local server writes one line per hit, kill and grenade burst to
`game/csgo/logs/*.log` (format checked against libserver.so / libengine2.so):

  L 12/14/2026 - 20:01:02: "kuhy<2><[U:1:1]><CT>" [x y z] attacked "Bot<3><BOT><TERRORIST>" [x y z]
      with "ak47" (damage "3") (damage_armor "0") (health "97") (armor "0") (hitgroup "chest")
  L ... "kuhy<2><[U:1:1]><CT>" [x y z] killed "Bot<3><BOT><TERRORIST>" [x y z] with "ak47" (headshot)
  L ... "kuhy<2><[U:1:1]><CT>" threw smokegrenade [x y z]     (where it burst)
  L ... World triggered "Round_Start"

Times have 1 s resolution (local clock, the same clock as the input log).
"Me" is any attacker that is not a bot: drills are offline, with bots only.

Scores:
  clean_runs   (crosshair prefire): runs with >= RUN_MIN_KILLS kills where every
               hit landed on the head. A run ends at a round start or after
               RUN_GAP s without a hit.
  hits_of_10   (spray): median, over sprays of >= SPRAY_MIN_BULLETS bullets, of the
               head/torso hits among the spray's first 10 bullets. Sprays come from
               the input log (mouse1 held); the bots barely take damage (spray.cfg),
               so they live through a whole spray. A spray during which a bot died
               is skipped.
  landed_of_5  (lineups): groups of throws of the same nade aimed at one spot
               (each burst within GROUP_R of the group's last one; `Z` rethrows
               are dropped). A group "lands" when its first throw bursts within
               LAND_R of the spot this lineup landed on before (data/lineups.json).
               A spot is learned from the last throw of a group with >= 2 throws.
  head_first_pct (peek setups): of the peeks (one bot life: my hits on it up to
               its death), the % whose first hit landed on the head. A missed
               shot leaves no line, so this is "the first bullet that connects",
               the one that decides a real duel. None below PEEK_MIN_COUNT peeks.
"""
from __future__ import annotations

import json
import math
import re
import statistics
import time
from dataclasses import dataclass, field
from pathlib import Path

from coach.paths import ROOT, cs2_dir

LINEUPS = ROOT / "data" / "lineups.json"

RUN_GAP = 20.0
RUN_MIN_KILLS = 5
BULLET_S = 0.1                 # AK-47 / M4A1-S cycle time (M4A4 0.09: close enough)
SPRAY_BULLETS = 10
SPRAY_MIN_BULLETS = 8          # a hold of >= 0.75 s; shorter is a burst, not a spray
SPRAY_MIN_COUNT = 5            # sprays needed for a score
ON_TARGET = {"head", "neck", "chest", "stomach"}
GROUP_R = 900.0                # units (~23 m): a miss still lands this close to the spot
LAND_R = {"smokegrenade": 90.0, "molotov": 120.0, "flashbang": 250.0, "hegrenade": 150.0, "decoy": 150.0}
RETHROW_R = 2.0
PEEK_MIN_COUNT = 10            # peeks needed for a score
PEEK_MOVED = 100.0             # units: a bot hit this far from its spot was moved (F6/F7)                # `sv_rethrow_last_grenade` bursts on the same spot

_LINE = re.compile(r"L (\d\d)/(\d\d)/(\d{4}) - (\d\d):(\d\d):(\d\d): (.*)")
_WHO = r'"(.*?)<(-?\d+)>(?:<([^>]*)><([^>]*)>)?"'
_POS = r"\[(-?\d+) (-?\d+) (-?\d+)\]"
_ATTACK = re.compile(_WHO + r" " + _POS + r" attacked " + _WHO + r" " + _POS
                     + r' with "([^"]*)".*?\(hitgroup "([^"]*)"\)')
_KILL = re.compile(_WHO + r" " + _POS + r" killed " + _WHO + r" " + _POS + r' with "([^"]*)"(.*)')
_THREW = re.compile(_WHO + r" threw (\w+) " + _POS)
_ROUND = 'World triggered "Round_Start"'


@dataclass(frozen=True)
class Ev:
    t: float
    kind: str                  # hit | kill | nade | round
    mine: bool = False
    victim: str = ""
    hitgroup: str = ""
    headshot: bool = False
    nade: str = ""
    pos: tuple[float, float, float] = (0.0, 0.0, 0.0)   # nade: the burst; hit/kill: the victim


@dataclass
class LogScore:
    lines: int = 0             # log lines seen in the session (0 = logging never came on)
    detail: dict = field(default_factory=dict)
    score: float | None = None


def log_files(since: float) -> list[Path]:
    """Log files the game touched since `since` (default `sv_logsdir logs`, plus one level down)."""
    d = cs2_dir()
    if not d:
        return []
    root = d / "game" / "csgo"
    out: list[Path] = []
    for pat in ("logs/*.log", "*/logs/*.log"):
        for p in root.glob(pat):
            try:
                if p.stat().st_mtime >= since:
                    out.append(p)
            except OSError:
                continue
    return sorted(set(out))


def _is_bot(steamid: str | None, uid: str) -> bool:
    """A Steam id ([U:1:n]) is a player whatever the user id: the host's is often <0>."""
    if steamid and steamid.startswith("[U:"):
        return False
    return steamid is None or steamid == "BOT" or uid == "0"


def parse_line(line: str) -> Ev | None:
    m = _LINE.match(line.strip())
    if not m:
        return None
    mo, dd, yy, hh, mi, ss, msg = m.groups()
    try:
        t = time.mktime((int(yy), int(mo), int(dd), int(hh), int(mi), int(ss), 0, 0, -1))
    except (OverflowError, ValueError):
        return None
    if _ROUND in msg:
        return Ev(t, "round")
    if (a := _ATTACK.search(msg)):
        g = a.groups()  # name uid steam team x y z | name uid steam team x y z | weapon hitgroup
        return Ev(t, "hit", mine=not _is_bot(g[2], g[1]), victim=f"{g[7]}<{g[8]}>", hitgroup=g[15],
                  pos=(float(g[11]), float(g[12]), float(g[13])))
    if (k := _KILL.search(msg)):
        g = k.groups()
        return Ev(t, "kill", mine=not _is_bot(g[2], g[1]), victim=f"{g[7]}<{g[8]}>", headshot="(headshot)" in g[15],
                  pos=(float(g[11]), float(g[12]), float(g[13])))
    if (n := _THREW.search(msg)):
        g = n.groups()
        return Ev(t, "nade", mine=not _is_bot(g[2], g[1]), nade=g[4],
                  pos=(float(g[5]), float(g[6]), float(g[7])))
    return None


def events(paths: list[Path], wins: list[tuple[float, float]], slack: float = 1.5) -> tuple[list[Ev], int]:
    """Parsed events inside the drill windows (+-slack for the 1 s log clock) and the session's line count."""
    seen: set[tuple[str, int]] = set()
    out: list[Ev] = []
    lines = 0
    lo = min((a for a, _ in wins), default=0) - slack
    hi = max((b for _, b in wins), default=0) + slack
    for p in paths:
        try:
            text = p.read_text(errors="replace")
        except OSError:
            continue
        nth: dict[str, int] = {}
        for ln in text.splitlines():
            nth[ln] = nth.get(ln, 0) + 1  # equal lines in one file are separate hits;
            if (ln, nth[ln]) in seen:     # the same one in two files (one-file mode) is not
                continue
            seen.add((ln, nth[ln]))
            ev = parse_line(ln)
            if ev is None or not lo <= ev.t <= hi:
                continue
            lines += 1
            if any(a - slack <= ev.t <= b + slack for a, b in wins):
                out.append(ev)
    out.sort(key=lambda e: e.t)
    return out, lines


# ---- crosshair prefire

def clean_runs(evs: list[Ev]) -> dict:
    runs: list[dict] = []
    cur: dict | None = None
    last_t = None
    for e in evs:
        if e.kind == "round" or (cur and last_t is not None and e.t - last_t > RUN_GAP and e.kind in ("hit", "kill")):
            if cur:
                runs.append(cur)
            cur = None
        if e.kind not in ("hit", "kill") or not e.mine:
            continue
        cur = cur or {"kills": 0, "hits": 0, "head": 0}
        if e.kind == "hit":
            cur["hits"] += 1
            cur["head"] += e.hitgroup == "head"
        else:
            cur["kills"] += 1
        last_t = e.t
    if cur:
        runs.append(cur)
    full = [r for r in runs if r["kills"] >= RUN_MIN_KILLS]
    clean = [r for r in full if r["hits"] and r["head"] == r["hits"]]
    hits = sum(r["hits"] for r in runs)
    head = sum(r["head"] for r in runs)
    return {"runs": len(full), "clean_runs": len(clean),
            "head_pct": round(100 * head / hits, 1) if hits else None}


# ---- spray

def sprays(input_evs: list[tuple[float, str, str]]) -> list[tuple[float, int]]:
    """(press time, bullets in the first 10) for every mouse1 hold long enough to be a spray."""
    out: list[tuple[float, int]] = []
    down: float | None = None
    for t, kind, code in input_evs:
        if code != "1":
            continue
        if kind == "b+":
            down = t
        elif kind == "b-" and down is not None:
            bullets = min(SPRAY_BULLETS, 1 + int((t - down) / BULLET_S))
            if bullets >= SPRAY_MIN_BULLETS:
                out.append((down, bullets))
            down = None
    return out


def spray_hits(evs: list[Ev], holds: list[tuple[float, int]]) -> dict:
    """Head/torso hits per spray. Log seconds are whole, so a hit at second s belongs to the
    spray whose first-10-bullet span [floor(down), floor(down + n*BULLET_S)] holds s."""
    mine = [e for e in evs if e.mine and e.kind in ("hit", "kill")]
    per: list[int] = []
    used: set[int] = set()
    for down, n in holds:
        lo, hi = math.floor(down), math.floor(down + n * BULLET_S)
        if any(lo <= e.t <= hi for e in mine if e.kind == "kill"):
            continue  # a bot died mid-spray: the rest of it had nothing to hit
        hits = 0
        for i, e in enumerate(mine):
            if e.kind == "hit" and i not in used and lo <= e.t <= hi and e.hitgroup in ON_TARGET and hits < n:
                hits += 1
                used.add(i)
        per.append(round(hits * SPRAY_BULLETS / n))
    return {"sprays": len(per), "hits_of_10": statistics.median(per) if len(per) >= SPRAY_MIN_COUNT else None,
            "per_spray": per[-20:]}


# ---- lineups

def _dist(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return math.dist(a, b)


def nade_groups(evs: list[Ev]) -> list[list[Ev]]:
    groups: list[list[Ev]] = []
    for e in (x for x in evs if x.kind == "nade" and x.mine):
        g = groups[-1] if groups else None
        if g and g[-1].nade == e.nade and _dist(g[-1].pos, e.pos) <= RETHROW_R:
            continue  # Z: the same throw replayed
        if g and g[-1].nade == e.nade and _dist(g[-1].pos, e.pos) <= GROUP_R:
            g.append(e)
        else:
            groups.append([e])
    return groups


def load_lineups() -> dict:
    try:
        return json.loads(LINEUPS.read_text())
    except (OSError, json.JSONDecodeError):
        return {}


def landed(evs: list[Ev], mapname: str, book: dict) -> dict:
    """Score the groups against known spots; returns the spots learned this session too."""
    spots = [s for s in book.get(mapname, [])]
    new: list[dict] = []
    tried = hit = 0
    for g in nade_groups(evs):
        r = LAND_R.get(g[0].nade, 150.0)
        near = [s for s in spots + new if s["nade"] == g[0].nade and _dist(tuple(s["pos"]), g[-1].pos) <= r]
        if near:
            tried += 1
            hit += any(_dist(tuple(s["pos"]), g[0].pos) <= r for s in near)
        elif len(g) >= 2:
            new.append({"nade": g[0].nade, "pos": list(g[-1].pos)})
    return {"lineups_tried": tried, "landed_of_5": min(5, hit) if tried else None, "learned": new}


def save_lineups(mapname: str, new: list[dict]) -> None:
    """Add spots; one already known (same nade, within half its landing radius) is not added twice."""
    book = load_lineups()
    spots = book.setdefault(mapname, [])
    fresh = [s for s in new if not any(
        k["nade"] == s["nade"] and _dist(tuple(k["pos"]), tuple(s["pos"])) <= LAND_R.get(s["nade"], 150.0) / 2
        for k in spots)]
    if not fresh:
        return
    spots.extend(fresh)
    LINEUPS.parent.mkdir(exist_ok=True)
    tmp = LINEUPS.with_suffix(".tmp")
    tmp.write_text(json.dumps(book, indent=1))
    tmp.replace(LINEUPS)


# ---- peek setups

def head_first(evs: list[Ev]) -> dict:
    """Per peek, was my first hit a head hit? A peek is one bot on one spot: it ends when the
    bot dies, when a round starts, or when the bot shows up elsewhere (F6/F7 moved it; it is
    frozen, so it never walks). A head hit that leaves it alive (armor) still counts as head."""
    first: dict[str, tuple[bool, tuple[float, float, float]]] = {}  # victim -> (head, spot)
    peeks: list[bool] = []
    for e in evs:
        if e.kind == "round":
            peeks += [h for h, _ in first.values()]
            first = {}
            continue
        if not e.mine or e.kind not in ("hit", "kill"):
            continue
        cur = first.get(e.victim)
        if cur and _dist(cur[1], e.pos) > PEEK_MOVED:
            peeks.append(cur[0])
            del first[e.victim]
        if e.kind == "hit":
            first.setdefault(e.victim, (e.hitgroup == "head", e.pos))
        else:  # a kill logs its hit first; one without counts by its headshot flag
            peeks.append(first.pop(e.victim, (e.headshot, e.pos))[0])
    peeks += [h for h, _ in first.values()]  # a peek still going at the end counts
    n = len(peeks)
    return {"peeks": n, "head_first": sum(peeks),
            "head_first_pct": round(100 * sum(peeks) / n, 1) if n >= PEEK_MIN_COUNT else None}


# ---- entry point

def score(metric: str, wins: list[tuple[float, float]], since: float, mapname: str | None,
          input_evs: list[tuple[float, str, str]]) -> LogScore:
    evs, lines = events(log_files(since), wins)
    out = LogScore(lines=lines)
    if metric in ("clean_runs", "gate_runs"):  # xhair's console fallback: no spots, plain clean runs
        out.detail = clean_runs(evs)
        out.score = out.detail["clean_runs"] if out.detail["runs"] else None
    elif metric in ("hits_first10", "hits_of_10"):  # spray's console fallback: its first 10 bullets already
        out.detail = spray_hits(evs, sprays(input_evs))
        out.score = out.detail["hits_of_10"]
    elif metric == "landed_of_5":
        out.detail = landed(evs, mapname or "", load_lineups())
        out.score = out.detail["landed_of_5"]
    elif metric == "head_first_pct":
        out.detail = head_first(evs)
        out.score = out.detail["head_first_pct"]
    return out
