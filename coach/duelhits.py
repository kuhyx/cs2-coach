"""His own shots in a lost duel, in the round guide's "Who shot first?" hint (plan
reports/review-plan-2026-12-22.md, F4: in 411 r4 his first shot hit the head for 95, the killer lived on
5 HP and his next shot came 0.16 s later; in D2a r3 his magazine was empty as his mate died).

    line(facts): ". You hit HEAD for 95, he had 5 HP left; your next shot came 0.16 s later",
                 ". You hit nothing in 6 shots", ...; '' when he never fired (or no hits read)
    empty(me): his magazine was empty (coach.trades' "me": {"weapon", "ammo"})
"""
from __future__ import annotations

from coach.duelmath import TICKRATE
from coach.trades import NOT_GUNS

EMPTY = "; your magazine was empty"


def part(group: str) -> str:
    """player_hurt's hitgroup as he reads it: 'left_arm' -> 'LEFT ARM'; 'generic' (no body part) -> 'him'."""
    return "him" if group in ("generic", "") else group.replace("_", " ").upper()


def _n(n: int, what: str) -> str:
    return f"{n} {what}{'' if n == 1 else 's'}"


def line(f: dict) -> str:
    """The hint's last part from coach.duelmath.facts: his first hit on the killer, the HP it left and the gap to his
    next shot; with more hits, the HP the last one left; his magazine when it was empty."""
    shots, hits = sorted(f.get("shots") or []), f.get("hits")
    if not shots or hits is None:  # never fired, or a report analysed before the hits were read
        return ""
    tail = EMPTY if f.get("ammo") == 0 else ""
    if not hits:
        return f". You hit nothing in {_n(len(shots), 'shot')}{tail}"
    h = hits[0]
    nxt = next((s for s in shots if s > h["t"] + 0.5 / TICKRATE), None)  # the shot that hit is on its tick
    after = f"your next shot came {nxt - h['t']:.2f} s later" if nxt is not None else "you fired no shot after it"
    more = f"; {_n(len(hits), 'hit')} in {_n(len(shots), 'shot')} left him on {hits[-1]['hp']} HP" if len(hits) > 1 else ""
    return f". You hit {part(h['hitgroup'])} for {h['dmg']}, he had {h['hp']} HP left; {after}{more}{tail}"


def empty(me: dict) -> bool:
    """A gun in his hand (not a grenade, knife or zeus) with no round in its magazine."""
    w = str(me.get("weapon") or "").lower()
    return me.get("ammo") == 0 and bool(w) and not any(x in w for x in (*NOT_GUNS, "zeus"))
