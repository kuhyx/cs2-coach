"""The callouts trainer's progress: which map names kuhy knows, and what to ask next.

The app quizzes one map at a time (app/lib/screens/callouts_screen.dart): a new name is
shown highlighted on the radar with four names to pick from, a name he got right once
comes back as "tap where it is". Spaced repetition in boxes: a right answer moves the name
up a box and away for longer (INTERVALS), a miss puts it back in box 0 and due again in a
few minutes; a right answer before the name is due counts but moves nothing. A name is
known from box KNOWN on: right twice, 10 minutes or more apart. The names he meets most in his own matches
(where he died, the duels he lost, the places his paths ran through) are asked first.

Progress lives in data/callouts.json: {map: {place: {"box", "due", "right", "wrong", "uid"}}}.
GET /api/callouts lists the maps (names known of total); /api/callouts/<map> gives the
map's names with their outlines in quiz order; POST /api/callout records one answer.

The app is offline-first: it keeps each map's quiz and scores answers on it by the same rule
(app/lib/data/callouts.dart), so the quiz carries the intervals and each name's due time, an
answer carries when it was given (`at`) and an id (`uid`, never counted twice), and `rev`
tells the phone which kept copy is old.
"""
from __future__ import annotations

import json
import re
import threading
import time
from collections import Counter
from pathlib import Path

from coach import callouts, gamefacts, history
from coach.paths import MATCHES, ROOT

PROGRESS = ROOT / "data" / "callouts.json"
INTERVALS = (600, 86400, 3 * 86400, 7 * 86400, 21 * 86400)  # seconds away after a right answer in box n
MISS_S = 300  # a missed name is due again after this
KNOWN = 2
MAP = re.compile(r"^[a-z0-9_]{1,40}$")
_seen: dict[Path, tuple[float, str, Counter]] = {}
_lock = threading.Lock()  # the GUI server answers on threads: one read-change-write at a time


def load() -> dict:
    try:
        d = json.loads(PROGRESS.read_text())
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def _card(prog: dict, m: str, place: str) -> dict:
    c = prog.get(m, {}).get(place) if isinstance(prog.get(m), dict) else None
    return c if isinstance(c, dict) else {}


def _box(c: dict) -> int:
    b = c.get("box", 0)
    return b if isinstance(b, int) and b >= 0 else 0


def _report(f: Path) -> tuple[str, Counter]:
    """(map, place -> times he was there) of one match report, read once per change."""
    mt = f.stat().st_mtime
    if f in _seen and _seen[f][0] == mt:
        return _seen[f][1:]
    try:
        r = json.loads(f.read_text())
    except (OSError, ValueError):
        r = {}
    n: Counter = Counter()
    for p, k in (r.get("death_places") or {}).items():
        n[p] += k if isinstance(k, int) else 0
    for d in r.get("lost_duels") or []:
        for side in ("me", "enemy"):
            n[str((d.get(side) or {}).get("place") or "")] += 1
    for path in r.get("paths") or []:
        for row in path.get("places") or []:
            n[str(row[0] if row else "")] += 1
    n.pop("", None)
    _seen[f] = (mt, str(r.get("map") or ""), n)
    return _seen[f][1:]


def seen() -> dict[str, Counter]:
    """Map -> place -> how often it came up in his matches."""
    out: dict[str, Counter] = {}
    for f in sorted(MATCHES.glob("*.json")):
        m, n = _report(f)
        out.setdefault(m, Counter()).update(n)
    return out


def played() -> Counter:
    """Map -> his matches and drill sessions on it."""
    n = Counter(m for m, _ in map(_report, sorted(MATCHES.glob("*.json"))))
    n.update(str(r.get("map") or "") for r in history.load())
    return n


def _rev(cards: list[dict]) -> str:
    """Changes with every name added or answer recorded."""
    n = sum(int(c.get("right") or 0) + int(c.get("wrong") or 0) for c in cards)
    return f"{len(cards)}-{n}-pl"  # "-pl": the names came with Polish ones (2026-12-29), a copy kept before is old


def order(places: list[dict], prog: dict, weight: Counter, now: float) -> list[dict]:
    """Due names first (the longest waiting first), then new ones (his most met first),
    then the rest by when they come due."""
    def key(e: dict) -> tuple:
        c = prog.get(e["place"], {})
        if not c:
            return 1, -weight[e["place"]], e["name"].lower()
        due = float(c.get("due") or 0)
        return (0 if due <= now else 2), due, e["name"].lower()
    return sorted(places, key=key)


def maps(now: float | None = None) -> list[dict]:
    """Each map's names known, due and in all; the maps he plays first."""
    now = time.time() if now is None else now
    prog, n = load(), played()
    out = []
    for m, places in callouts.load().items():
        cards = [_card(prog, m, e["place"]) for e in places]
        out.append({"map": m, "total": len(places), "known": sum(_box(c) >= KNOWN for c in cards),
                    "due": sum(bool(c) and float(c.get("due") or 0) <= now for c in cards),
                    "played": n[m], "rev": _rev(cards)})
    return sorted(out, key=lambda e: (-e["played"], e["map"]))


def quiz(m: str, now: float | None = None) -> dict | None:
    """Map m's names in quiz order, each with its outlines and box; None for an unknown map."""
    now = time.time() if now is None else now
    places = callouts.load().get(m)
    if not places:
        return None
    prog = load().get(m)
    prog = prog if isinstance(prog, dict) else {}
    weight = seen().get(m, Counter())
    rows, cards, pl = [], [], gamefacts.load()["pl"]
    for e in order(places, prog, weight, now):
        c = _card({m: prog}, m, e["place"])
        cards.append(c)
        rows.append(e | {"pl": str(pl.get(e["place"]) or ""), "seen": weight[e["place"]],
                         "box": _box(c), "known": _box(c) >= KNOWN,
                         "due": float(c.get("due") or 0) if c else None,
                         "right": int(c.get("right") or 0), "wrong": int(c.get("wrong") or 0)})
    return {"map": m, "known_at": KNOWN, "intervals": list(INTERVALS), "miss_s": MISS_S,
            "rev": _rev(cards), "places": rows}


def answer(body: dict, now: float | None = None) -> dict:
    """Record one answer {map, place, right[, at, uid]}; the name's new card. `at` is when he
    answered (the phone sends answers given offline later), never taken from the future; an
    answer with the card's last `uid` was already counted. ValueError for bad input."""
    now = time.time() if now is None else now
    at = body.get("at")
    if isinstance(at, (int, float)) and not isinstance(at, bool) and 0 < at < now:
        now = float(at)
    m, place, right = str(body.get("map") or ""), str(body.get("place") or ""), body.get("right")
    if not MAP.match(m) or not isinstance(right, bool):
        raise ValueError("map and right (true/false) needed")
    if place not in {e["place"] for e in callouts.load().get(m, [])}:
        raise ValueError(f"no place {place!r} on {m}")
    with _lock:
        prog = load()
        if not isinstance(prog.get(m), dict):
            prog[m] = {}
        c = _card(prog, m, place)
        uid = str(body.get("uid") or "")
        if uid and c.get("uid") == uid:
            return c
        box = _box(c)
        if right and c and float(c.get("due") or 0) > now:  # asked again early: no step up
            c |= {"right": int(c.get("right") or 0) + 1}
        elif right:
            c |= {"box": box + 1, "due": now + INTERVALS[min(box, len(INTERVALS) - 1)],
                  "right": int(c.get("right") or 0) + 1}
        else:
            c |= {"box": 0, "due": now + MISS_S, "wrong": int(c.get("wrong") or 0) + 1}
        if uid:
            c["uid"] = uid
        prog[m][place] = c
        PROGRESS.parent.mkdir(parents=True, exist_ok=True)
        tmp = PROGRESS.with_suffix(".tmp")
        tmp.write_text(json.dumps(prog, indent=1))
        tmp.replace(PROGRESS)
    return c


def route(path: str) -> tuple[int, bytes, str, dict] | None:
    """GET /api/callouts and /api/callouts/<map> for coach.gui_app; None for other paths."""
    js = "application/json"
    if path == "/api/callouts":
        return 200, json.dumps({"maps": maps()}).encode(), js, {}
    m = path.removeprefix("/api/callouts/")
    if m == path or not MAP.match(m):
        return None
    q = quiz(m)
    return (200, json.dumps(q).encode(), js, {}) if q else (404, b'{"error":"callouts"}', js, {})
