"""His own shots in a lost duel, in the round guide's "Who shot first?" hint (plan
reports/review-plan-2026-12-22.md, F4: in 411 r4 his first shot hit the head for 95, the killer lived on
5 HP and his next shot came 0.16 s later; in D2a r3 his magazine was empty as his mate died).

    line(facts): " · 🎯 HEAD −95 → 5 HP · ⏱ +0.16s" (the hit, the HP it left, his next shot),
                 " · 🎯 0/6", ...; '' when he never fired (or no hits read)
    empty(me): his magazine was empty (coach.trades' "me": {"weapon", "ammo"})
"""
from __future__ import annotations

from coach.duelmath import TICKRATE
from coach.trades import NOT_GUNS

EMPTY = " · 🔫 0"


def part(group: str) -> str:
    """player_hurt's hitgroup as he reads it: 'left_arm' -> 'LEFT ARM '; 'generic' (no body part) -> ''."""
    return "" if group in ("generic", "") else group.replace("_", " ").upper() + " "


def line(f: dict) -> str:
    """The hint's last part from coach.duelmath.facts: his first hit on the killer, the HP it left and the gap to his
    next shot; with more hits, the HP the last one left; his magazine when it was empty."""
    shots, hits = sorted(f.get("shots") or []), f.get("hits")
    if not shots or hits is None:  # never fired, or a report analysed before the hits were read
        return ""
    tail = EMPTY if f.get("ammo") == 0 else ""
    if not hits:
        return f" · 🎯 0/{len(shots)}{tail}"
    h = hits[0]
    nxt = next((s for s in shots if s > h["t"] + 0.5 / TICKRATE), None)  # the shot that hit is on its tick
    after = f"+{nxt - h['t']:.2f}s" if nxt is not None else "✗"
    more = f" · {len(hits)}/{len(shots)} 🎯 → {hits[-1]['hp']} HP" if len(hits) > 1 else ""
    return f" · 🎯 {part(h['hitgroup'])}−{h['dmg']} → {h['hp']} HP · ⏱ {after}{more}{tail}"


def empty(me: dict) -> bool:
    """A gun in his hand (not a grenade, knife or zeus) with no round in its magazine."""
    w = str(me.get("weapon") or "").lower()
    return me.get("ammo") == 0 and bool(w) and not any(x in w for x in (*NOT_GUNS, "zeus"))
