"""The moments of a match to watch, picked by the leak that repeats (kuhy, 2026-12-19: "REALLY all
review points are about either not trading or losing opening duels? That's it?").

The demo guides coaches go by (csdb.gg, mapsense.gg, recoilanalytics.com, tapin.gg, boosteria.org,
rankrise.net): sort every death into ONE category, find the one that repeats more than twice,
and leave him one leak, one in-game cue, one drill. Lost rounds first; won rounds still count.

coach.deathkinds gives each death (and missed trade) every reason the demo shows. Here each gets
one "kind": the first of KINDS it has, the more concrete fault first. The kinds are counted
("death_kinds"); the leak is the most counted, ties broken by his recent matches' counts. The
flags: up to LEAK_FLAGS of the leak's clearest moments (lost rounds first), then the best one or
two of each other kind, FLAGS in all, so never one kind only:

    flagged_rounds: [{"tick": 5 s before, "round", "place", "killer_weapon", "why", "cmd", "kind",
                      "leak": bool, "death_tick": the death (a missed trade: the mate's death),
                      "also": the other reasons, "mate_dist", "seen_by", "held": the grenades
                      he still had (coach.roundguide asks about them)}]
    leak: {"kind", "label", "count", "of", "cue", "drill"}  (drill: a plan drill in play today)
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import date
from pathlib import Path

from coach import drillplan, weekhours
from coach.paths import MATCHES

LEAD = 5 * 64        # flags start this many ticks before the death (coach.roundguide.FLAG_LEAD)
FLAGS = 7
LEAK_FLAGS = 4
OTHER_FLAGS = 2      # of one kind that is not the leak
RECENT = 5           # earlier matches whose counts break a tie

# kind -> (category, label, the in-game cue, the drills that train it, first in play wins)
KINDS = {
    "moving": ("aim", "Shooting while moving", "Stop, then shoot: let go of the key or tap the other way before you click.", ["strafe"]),
    "crossfire": ("positioning", "Open to several angles", "Peek so one angle sees you at a time; clear or smoke the others first.", ["peeks"]),
    "crosshair": ("aim", "Crosshair off the angle", "Walk with the crosshair at head height on the corner he can be at.", ["xhair"]),
    "alone": ("positioning", "Dying alone", "Check the radar before you peek: a mate close enough to trade you.", ["timings"]),
    "flank": ("positioning", "Shot from an unwatched angle", "Know which angles are still open: a mate or a smoke on them before you turn away.", ["peeks"]),
    "trade": ("decision", "Missed trades", "Mate fighting next to you: swing right behind him while his killer is busy.", ["trade"]),
    "utility": ("utility", "Dying with utility", "A grenade you die with is wasted: flash or molly the angle before you peek it.", ["flashes", "smokes", "mollies", "nades", "util"]),
    "first_lost": ("aim", "Fired first, lost anyway", "First bullet still and at the head, then burst: don't hold the spray on the move.", ["spray"]),
    "caught": ("positioning", "Caught without a shot", "Clear one angle at a time, crosshair where he will appear.", ["peeks", "xhair"]),
    "spot": ("positioning", "The same death spot", "Same place again: play it another way (another angle, a flash first, or hold back).", ["peeks"]),
    "opening": ("decision", "Lost opening duels", "Don't take the first duel dry: wait for info, a flash or a mate who trades you.", ["peeks"]),
    "duel": ("aim", "Even duels lost", "Even duels are coin flips: take them with a flash or a mate, or not at all.", ["peeks"]),
    "other": ("other", "Other deaths", "", []),
}


def kind(m: dict) -> str:
    return next(k for k in KINDS if k in m["reasons"])


def counts(ms: list[dict]) -> dict[str, int]:
    """kind -> moments of it, most first."""
    return dict(Counter(kind(m) for m in ms).most_common())


def recent(demo: str, folder: Path | None = None, n: int = RECENT) -> list[dict[str, int]]:
    """The "death_kinds" of his newest `n` other match reports (in `folder`, default MATCHES)."""
    files = sorted((p for p in (folder or MATCHES).glob("*.json") if p.stem != Path(demo).stem), key=lambda p: p.stat().st_mtime)
    out = []
    for p in files[-n:]:
        try:
            out.append(json.loads(p.read_text()).get("death_kinds") or {})
        except (OSError, ValueError):
            continue
    return out


def drill(k: str, plan: dict | None = None, day: date | None = None) -> str | None:
    """The first drill of kind `k` in play on `day` (default: today)."""
    playing = {d["id"] for d in weekhours.live(plan or drillplan.read(), day or date.today())}
    return next((d for d in KINDS[k][3] if d in playing), None)


def _best(ms: list[dict], k: str) -> list[dict]:
    """The moments of kind `k`, the clearest first: lost rounds, then the higher score."""
    return sorted((m for m in ms if kind(m) == k), key=lambda m: (m["won"] is True, -m["score"].get(k, 0), m["tick"]))


def flag(m: dict, leak: bool) -> dict:
    k, t = kind(m), m["tick"] - LEAD
    return {"tick": t, "round": m["round"], "place": m["place"], "killer_weapon": m["killer_weapon"],
            "why": m["reasons"][k], "cmd": f"demo_gototick {t}", "kind": k, "leak": leak, "death_tick": m["tick"],
            "also": [w for x, w in m["reasons"].items() if x != k],
            "mate_dist": m.get("mate_dist"), "seen_by": m.get("seen_by"), "held": m.get("nades") or []}


def pick(ms: list[dict], before: list[dict[str, int]], plan: dict | None = None,
         day: date | None = None) -> tuple[list[dict], dict | None, dict[str, int]]:
    """The flags, the leak (None: nothing to watch) and the counts of moments `ms`."""
    c = counts(ms)
    real = [k for k in c if k != "other"]
    if not real:
        return [], None, c
    past = Counter()
    for b in before:
        past.update(b)
    top = max(real, key=lambda k: (c[k], past[k], -list(KINDS).index(k)))
    others = sorted((k for k in real if k != top), key=lambda k: (-c[k], -past[k], list(KINDS).index(k)))
    chosen = [(m, True) for m in _best(ms, top)[:LEAK_FLAGS]]
    for i in range(OTHER_FLAGS):
        for k in others:
            if len(chosen) < FLAGS and len(best := _best(ms, k)) > i:
                chosen.append((best[i], False))
    chosen += [(m, True) for m in _best(ms, top)[LEAK_FLAGS:FLAGS - len(chosen) + LEAK_FLAGS]]
    _cat, label, cue, _ = KINDS[top]
    leak = {"kind": top, "label": label, "count": c[top], "of": len(ms), "cue": cue, "drill": drill(top, plan, day)}
    leaks = sorted((f for f in chosen if f[1]), key=lambda f: f[0]["tick"])
    rest = sorted((f for f in chosen if not f[1]), key=lambda f: f[0]["tick"])
    return [flag(m, lk) for m, lk in leaks + rest], leak, c
