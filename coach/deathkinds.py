"""Every death of a match, and every trade he missed, with each reason the demo shows for it
(kuhy, 2026-12-19: "REALLY all review points are about either not trading or losing opening duels?
That's it?"). How coaches review a demo (csdb.gg, mapsense.gg, recoilanalytics.com, tapin.gg,
boosteria.org, rankrise.net demo guides): start from the deaths, sort each into one category (aim,
positioning, utility, decision), find the one that repeats. coach.matchflags picks the one kind
per moment and the moments to watch; this finds what each could be:

    {"tick": the death (a missed trade: the mate's death), "round": 1-based, "place", "killer_weapon",
     "won": his side won the round (None: not known), "nades": grenades he still held, "mate_dist",
     "seen_by", "reasons": {kind: why}, "score": {kind: how clear a case (higher: clearer)}}

aim: moving (shot while moving), crosshair (far off him as he fired), first_lost (fired first and
still lost), duel (still and on him, lost anyway: only when nothing else fits). positioning: alone
(nearest teammate past ISOLATED_DIST), crossfire (2+ enemies had him spotted), flank (shot from
BEHIND degrees or more off his view), spot (a place he died SPOT_REPEAT times or more), caught
(never fired back). utility: died holding grenades. decision:
opening (the round's first death), trade (a mate died near him in sight of the killer, who lived; not when a
closer enemy had him busy and the killer stood far, coach.tradebusy: kind "other", never flagged).
other: no reason found (a grenade or fall death). Economy has no data in the demo parse yet.
"""
from __future__ import annotations

import re
from collections import Counter

from coach import duelmath, tradebusy

ISOLATED_DIST = 1200.0     # as coach.analyze: no teammate within this, nobody can trade him
CLOSE = 20.0               # degrees off his head as the killer fired: past a small flick
BEHIND = 90.0              # degrees off: the killer came from his side or back, an angle he didn't watch
SAME = 0.1                 # s: two first shots this close are the same moment
ENGAGED = 1.0              # s: his first shot more than this before the killer's was another fight
SPOT_REPEAT = 3            # deaths at one place in a match that make it a pattern


def _place(p: str) -> str:
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", p)


def _nth(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def _aim(f: dict, reasons: dict, score: dict) -> None:
    if f["speed"] is not None and f["speed"] > f["limit"]:
        reasons["moving"] = f"shot while moving: {f['speed']} u/s at your first bullet (accurate below {f['limit']})"
        score["moving"] = round(f["speed"] / f["limit"], 2)
    if f["off"] is not None and f["off"] >= BEHIND:
        reasons["flank"] = f"shot from an angle you didn't watch: {f['off']:.0f}° from where you looked"
        score["flank"] = f["off"]
    elif f["off"] is not None and f["off"] >= CLOSE:
        reasons["crosshair"] = f"crosshair {f['off']:.0f}° off him when he fired"
        score["crosshair"] = f["off"]
    if f["gap"] is not None and -ENGAGED < f["gap"] <= -SAME:
        reasons["first_lost"] = f"you fired first, {-f['gap']:.2f} s before him, and still lost the duel"
        score["first_lost"] = -f["gap"]
    if f["mine"] is None and f["his"] is not None:
        reasons["caught"] = "you never fired back: he had the angle on you first"
        score["caught"] = 1


def death(d, ctx: dict, trace: dict | None, opening: bool, thrown: int, where: tuple[int, int]) -> dict:
    """One death. `d`: its player_death row; `ctx`: coach.deathctx's; `trace`: its lost duel's
    (coach.duels); `thrown`: grenades he threw that round before it; `where`: (this is the nth
    death at its place, of how many there this match)."""
    reasons: dict[str, str] = {}
    score: dict[str, float] = {}
    place = d.user_last_place_name if isinstance(d.user_last_place_name, str) else None
    mate, seen, held = ctx.get("mate_dist"), ctx.get("seen_by") or 0, ctx.get("nades") or []
    out = {"tick": int(d.tick), "round": int(d.total_rounds_played) + 1, "place": place, "killer_weapon": d.weapon,
           "won": ctx.get("won"), "nades": held, "mate_dist": mate, "seen_by": seen, "reasons": reasons, "score": score} | (
        {"mate_saw": ctx["mate_saw"]} if "mate_saw" in ctx else {}) | ({"in_hand": ctx["in_hand"]} if "in_hand" in ctx else {})
    killer = getattr(d, "attacker_steamid", None)
    if not killer or killer == d.user_steamid or getattr(d, "attacker_team_num", None) == d.user_team_num:
        reasons["other"] = f"no enemy's kill: {d.weapon}"  # the world, himself or a teammate
        return out
    f = duelmath.facts(trace)
    if f:
        _aim(f, reasons, score)
    if mate is not None and mate > ISOLATED_DIST:
        reasons["alone"] = f"died alone: nearest teammate {mate} u away"
        score["alone"] = mate
    if seen >= 2:
        reasons["crossfire"] = f"{seen} enemies had you in sight: open to {seen} angles at once"
        score["crossfire"] = seen
    nth, of = where
    if of >= SPOT_REPEAT:
        reasons["spot"] = f"{_nth(nth)} of your {of} deaths at {_place(place)} this match"
        score["spot"] = nth
    if held:
        reasons["utility"] = (f"died holding {_plural(len(held), 'grenade')} you never threw: {', '.join(held)}" if not thrown
                              else f"died with {', '.join(held)} still unthrown ({thrown} thrown before)")
        score["utility"] = len(held) + (0 if thrown else 1)
    if opening:
        reasons["opening"] = "lost the opening duel: your team played 4 v 5 from there"
        score["opening"] = 1
    if not reasons:
        if f:
            reasons["duel"] = (f"even duel lost: you were still ({f['speed']} u/s) and {f['off']:.0f}° off him"
                               if f["speed"] is not None and f["off"] is not None else "duel lost with no clear mistake")
        else:
            reasons["other"] = f"killed by {d.weapon}"
    return out


def trade(c: dict) -> dict:
    """A missed trade chance (coach.trades) where he or the killer saw the other."""
    seen = c["seen_s"]
    when = "at once" if seen < SAME else f"{seen:.1f} s after"
    busy = tradebusy.not_trade(c)
    return {"tick": c["tick"], "round": c["round"] + 1, "place": c.get("place"),
            "killer_weapon": (c.get("killer") or {}).get("weapon"), "won": None, "nades": [],
            "dist": c.get("dist"), "killer_dist": c.get("killer_dist"), "seen_s": seen, "busy": c.get("busy"),
            "reasons": {"other": f"{tradebusy.NOT_TRADE}: {c['busy']} {'enemy' if c['busy'] == 1 else 'enemies'} nearer you than his killer "
                                 f"({c.get('killer_dist')} u)"} if busy else
                       {"trade": f"missed trade: your mate died {c.get('dist')} u from you, his killer in sight "
                                 f"{when}, and you didn't swing"},
            "score": {} if busy else {"trade": -(c.get("dist") or 0)}}


def moments(my_deaths, ctx: dict[int, dict], duels: list[dict], openings: set[int], chances: list[dict],
            throws: list[dict]) -> list[dict]:
    """Every death of `my_deaths` (coach.analyze's frame) and every missed trade he could see, by tick."""
    traces = {d["tick"]: d.get("trace") for d in duels}
    places = Counter(my_deaths.user_last_place_name.dropna())
    nth: Counter = Counter()
    out = []
    for d in my_deaths.sort_values("tick").itertuples():
        nth[d.user_last_place_name] += 1
        rnd, t = int(d.total_rounds_played), int(d.tick)
        thrown = sum(1 for x in throws if x.get("round") == rnd and int(x.get("tick") or 0) < t)
        out.append(death(d, ctx.get(t, {}), traces.get(t), t in openings, thrown,
                         (nth[d.user_last_place_name], places.get(d.user_last_place_name, 0))))
    out += [trade(c) for c in chances if c.get("outcome") == "missed" and c.get("seen_s") is not None]
    return sorted(out, key=lambda m: m["tick"])
