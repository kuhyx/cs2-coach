"""Where he dies in matches orders the lineups drill's new lineups (review 1797577730: his round
reviews name Upper Tunnel in 5 of 5 deaths, Lower Tunnel 3x, Long A 3x; the planner took the
flash that opens Upper Tunnel no sooner than any other).

places(): his deaths by place (the match report's "death_places", the place at each death) over
his newest MATCHES_N analyzed matches of the map, the places with DEATHS or more. tags(): the book
lineups released in such a place (the place of the nearest spot he stood at in those matches,
round path entries and throw releases, within RELEASE_R) or whose callout names it ("Upper Tunnels
Anti Push" names UpperTunnel), each with "died": {"place", "n"}. coach.nadeplan.plan() takes up to
half its new ones from them first, inside the unlocked technique and after his match habits
(coach.nadehabit), so the session still covers other calls. The call line stays as it is (kuhy
2026-12-18, the HUD budget): the deaths go to the spot and the plan's counts for the review.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path

from coach.paths import DEMOS, MATCHES
from coach.peekreplay import pretty

MATCHES_N = 3      # his newest matches of the map
DEATHS = 3         # deaths at a place in them: its lineups come first
RELEASE_R = 250.0  # a release this close (u) to a spot he stood at in a match is in its place
_SAME = {"bombsite": "site", "low": "lower", "middle": "mid", "of": "", "the": ""}


def _played(p: Path) -> float:
    dem = DEMOS / f"{p.stem}.dem"
    return (dem if dem.exists() else p).stat().st_mtime


def reports(mp: str, folder: Path | None = None, n: int = MATCHES_N) -> list[dict]:
    """His newest `n` match reports of map `mp` (in `folder`, default MATCHES), newest last."""
    out = []
    for p in sorted((folder or MATCHES).glob("*.json"), key=_played):
        try:
            m = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(m, dict) and m.get("map") == mp:
            out.append(m)
    return out[-n:]


def places(ms: list[dict], least: int = DEATHS) -> dict[str, int]:
    """place -> his deaths there in matches `ms`, the places with `least` or more."""
    c = Counter()
    for m in ms:
        c.update({k: v for k, v in (m.get("death_places") or {}).items() if isinstance(v, int)})
    return {k: v for k, v in c.most_common() if v >= least}


def words(s: str) -> set[str]:
    """'UpperTunnel' / 'Upper Tunnels Anti Push' -> {'upper', 'tunnel', ...}: one spelling each."""
    s = re.sub(r"(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", re.sub(r"(?<=Top)of", " of ", s))
    ws = (w.lower() for w in re.findall(r"[A-Za-z0-9]+", s))
    return {x for w in ws if (x := _SAME.get(w, w[:-1] if len(w) > 3 and w.endswith("s") else w))}


def stood(ms: list[dict]) -> list[tuple[str, list[float]]]:
    """(place, x y z) of the spots he stood at in matches `ms`: round path place entries, releases."""
    out = []
    for m in ms:
        out += [(e[0], e[3:6]) for p in m.get("paths") or [] for e in p.get("places") or [] if len(e) >= 6 and e[0]]
        out += [(t["place"], t["from"][:3]) for t in m.get("throws") or [] if t.get("place") and len(t.get("from") or []) >= 3]
    return out


def release(pos: list[float], at: list[tuple[str, list[float]]]) -> str | None:
    """The place of a release at `pos`: the nearest spot of `at` within RELEASE_R, else None."""
    if len(pos) < 3:
        return None
    d, place = min(((math.dist(p, pos[:3]), k) for k, p in at), default=(RELEASE_R + 1, None))
    return place if d <= RELEASE_R else None


def tags(book: list[dict], folder: Path | None = None) -> dict[str, dict]:
    """label -> {"place", "n"}: the book lineups of `book` (one map) released in or calling a place
    he died at DEATHS or more times in his newest matches of the map (the most deaths first)."""
    if not book:
        return {}
    ms = reports(book[0].get("map") or "", folder)
    died = places(ms)
    if not died:
        return {}
    at, out = stood(ms), {}
    for s in book:
        here = release(s.get("pos") or [], at)
        call = words(s.get("callout") or "")
        hit = [k for k in died if k == here or words(k) <= call]
        if hit:
            out[s["label"]] = {"place": pretty(hit[0]), "n": died[hit[0]]}
    return out


def first(ranked: list[tuple], died: dict[str, dict], cap: int) -> set[str]:
    """The labels of up to `cap` lineups of `ranked` (nadeplan.plan's (technique, not habit, calls,
    n, lineup), best first) that he died at: the lowest technique, his habits, the most deaths first."""
    up = sorted((t for t in ranked if t[-1]["label"] in died), key=lambda t: (t[0], t[1], -died[t[-1]["label"]]["n"], *t[2:4]))
    return {t[-1]["label"] for t in up[:cap]}
