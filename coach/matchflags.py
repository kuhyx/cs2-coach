"""The moments of a match to watch, picked by the leak that repeats (kuhy, 2026-12-19: "REALLY all
review points are about either not trading or losing opening duels? That's it?").

The demo guides coaches go by (csdb.gg, mapsense.gg, recoilanalytics.com, tapin.gg, boosteria.org,
rankrise.net): sort every death into ONE category, find the one that repeats more than twice,
and leave him one leak, one in-game cue, one drill. Lost rounds first; won rounds still count.

coach.deathkinds gives each death (and missed trade) every reason the demo shows. Here each gets
one "kind": the first of KINDS it has, the more concrete fault first. coach.economy adds the
economy kinds (a lost round's gun not saved, a death to an eco, a buy off the team's) and the
rounds whose buy broke from the team's. The kinds are counted
("death_kinds"); the leak is the most counted, ties broken by his recent matches' counts. The
flags (n of them, FLAGS at most: coach.flagbudget sizes n to his review week): one or two
(LEAK_FLAGS) of the leak's clearest moments (lost rounds first), then the best one or two of each
other kind, the kinds he reads wrong first (READ_WRONG) and the ones he reads right (READ_RIGHT) last
(plan reports/review-plan-2026-12-19.md, R1: Claude found his read wrong in 9 of 21 round reviews,
most on where he stood and when to fight; his moving and utility deaths he reads right), then more
of the leak, so never one kind only. Shown in that order, each group by tick:

    flagged_rounds: [{"tick": 5 s before, "round", "place", "killer_weapon", "why", "cmd", "kind",
                      "leak": bool, "death_tick": the death (a missed trade: the mate's death),
                      "also": the other reasons, "won": his side won the round (None: not
                      known; coach.fightcall), "mate_dist", "seen_by", "held": the grenades he still had
                      (coach.roundguide asks about them), "eco": the round's money (coach.economy;
                      an economy kind's questions read it), "repeat_of": the review of a flag of its kind he
                      read right that week, from the week's 3rd flag of the kind on (coach.roundrepeat,
                      added as the state is served)}]
    leak: {"kind", "label", "count", "of", "cue", "drill", "practice"}  (drill: a plan drill in play
          today; practice: PRACTICE's step for his next match, None for the other kinds)

The economy kinds are no aim or utility skill, so no drill on our server trains them: a buy is
learned where it is made, in his matches. Each gets one PRACTICE step for the next match instead
(the guides' own check: csdb.gg "buy decisions aligned with your team's economy", mapsense.gg
"Were buys synchronised?"); anti_eco, lost to pistols up close, also takes the trade drill.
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
LEAK_FLAGS = 2       # of the leak before the other kinds (more of it only to fill up)
OTHER_FLAGS = 2      # of one kind that is not the leak
RECENT = 5           # earlier matches whose counts break a tie
# the kinds his round reviews read wrong (where he stood, when to fight) and right (R1)
READ_WRONG = ("crosshair", "flank", "caught", "alone", "save", "first_lost")
READ_RIGHT = ("moving", "utility")

# kind -> (category, label, the in-game cue, the drills that train it, first in play wins)
KINDS = {
    "moving": ("aim", "Shooting while moving", "Stop, then shoot: let go of the key or tap the other way before you click.", ["strafe"]),
    "crossfire": ("positioning", "Open to several angles", "Peek so one angle sees you at a time; clear or smoke the others first.", ["peeks"]),
    "crosshair": ("aim", "Crosshair off the angle", "Walk with the crosshair at head height on the corner he can be at.", ["xhair"]),
    "alone": ("positioning", "Dying alone", "Check the radar before you peek: a mate close enough to trade you.", ["timings"]),
    "flank": ("positioning", "Shot from an unwatched angle", "Know which angles are still open: a mate or a smoke on them before you turn away.", ["peeks"]),
    "trade": ("decision", "Missed trades", "Mate fighting next to you: swing right behind him while his killer is busy.", ["trade"]),
    "utility": ("utility", "Dying with utility", "A grenade you die with is wasted: flash or molly the angle before you peek it.", ["flashes", "smokes", "mollies", "nades", "util"]),
    "save": ("economy", "Dying on a lost round's save", "Down 2 or more in a lost round: save the gun for the next buy, don't take the hero fight.", []),
    "anti_eco": ("economy", "Dying to an eco", "They are on pistols: keep your distance, trade each other and never let one of them close in.", ["trade"]),
    "first_lost": ("aim", "Fired first, lost anyway", "First bullet still and at the head, then burst: don't hold the spray on the move.", ["spray"]),
    "caught": ("positioning", "Caught without a shot", "Clear one angle at a time, crosshair where he will appear.", ["peeks", "xhair"]),
    "spot": ("positioning", "The same death spot", "Same place again: play it another way (another angle, a flash first, or hold back).", ["peeks"]),
    "opening": ("decision", "Lost opening duels", "Don't take the first duel dry: wait for info, a flash or a mate who trades you.", ["peeks"]),
    "duel": ("aim", "Even duels lost", "Even duels are coin flips: take them with a flash or a mate, or not at all.", ["peeks"]),
    "buy_alone": ("economy", "Buying while the team saves", "Look at the team's money before you buy: when they save, save with them.", []),
    "save_alone": ("economy", "Saving while the team buys", "The team buys and you have the money: buy with them, five guns win rounds.", []),
    "no_drop": ("economy", "No drop for a broke mate", "Money for two rifles and a mate on a pistol: drop him one before the round starts.", []),
    "other": ("other", "Other deaths", "", []),
}
# economy kind -> its step for the next match (none of the server drills trains a buy)
PRACTICE = {
    "save": "Next match, every lost round: once you are 2 down, say \"saving\" and hide with the gun until the round ends.",
    "anti_eco": "Next match, when Tab shows them on pistols: hold long angles beside a mate and let none of them close in.",
    "buy_alone": "Next match, every freeze time: Tab before you buy; if 3 or more teammates are under $2000, save with them.",
    "save_alone": "Next match, every freeze time: Tab before you buy; if the team buys and you have $3700, buy with them.",
    "no_drop": "Next match, every freeze time: Tab for a teammate under $3700; if you have $3700 over yours, buy him a rifle and drop it (G).",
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
            "also": [w for x, w in m["reasons"].items() if x != k], "won": m.get("won"),
            "mate_dist": m.get("mate_dist"), "seen_by": m.get("seen_by"), "held": m.get("nades") or []} | ({"eco": m["eco"]} if "eco" in m else {}) \
        | ({"mate_saw": m["mate_saw"]} if "mate_saw" in m else {}) | ({"in_hand": m["in_hand"]} if "in_hand" in m else {})


def _order(k: str) -> int:
    """Which other kinds are flagged first: those he reads wrong, then the rest, then those he reads right."""
    return 0 if k in READ_WRONG else 2 if k in READ_RIGHT else 1


def pick(ms: list[dict], before: list[dict[str, int]], plan: dict | None = None,
         day: date | None = None, n: int = FLAGS) -> tuple[list[dict], dict | None, dict[str, int]]:
    """The flags (`n` at most), the leak (None: nothing to watch) and the counts of moments `ms`."""
    c = counts(ms)
    real = [k for k in c if k != "other"]
    if not real:
        return [], None, c
    past = Counter()
    for b in before:
        past.update(b)
    top = max(real, key=lambda k: (c[k], past[k], -list(KINDS).index(k)))
    others = sorted((k for k in real if k != top), key=lambda k: (_order(k), -c[k], -past[k], list(KINDS).index(k)))
    first = min(LEAK_FLAGS, (n + 1) // 2)  # one of the leak when only 2 or 1 flags fit
    chosen = [(m, True) for m in _best(ms, top)[:first]]
    for i in range(OTHER_FLAGS):
        for k in others:
            if len(chosen) < n and len(best := _best(ms, k)) > i:
                chosen.append((best[i], False))
    chosen += [(m, True) for m in _best(ms, top)[first:first + n - len(chosen)]]
    _cat, label, cue, _ = KINDS[top]
    leak = {"kind": top, "label": label, "count": c[top], "of": len(ms), "cue": cue, "drill": drill(top, plan, day),
            "practice": PRACTICE.get(top)}
    leaks = sorted((f for f in chosen if f[1]), key=lambda f: f[0]["tick"])
    rest = sorted((f for f in chosen if not f[1]), key=lambda f: (_order(kind(f[0])), f[0]["tick"]))
    return [flag(m, lk) for m, lk in leaks + rest], leak, c
