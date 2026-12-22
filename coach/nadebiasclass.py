"""The bias line from the throw's own grenade type (review 1797771266: his molotov throws showed
the flash line "Ramp Fash From T Ramp + 3 more: 8 misses LOW" for 8 throws, and his own molly
misses, 2.3° low on Close & Fence and Goose, were never named).

The plugin's BiasClass.cs: each blind throw has its class (of(), from the row's "nade": smoke,
flash, molotov with incgrenade, he). coach.nadebias.line runs over the throws of the spot's class
alone; when that class has fewer than nadebias.MIN small misses it runs over the other classes'
throws, and a line from them says so, "From your FLASHES: Ramp Flash From T Ramp + 3 more:
8 misses LOW (avg 2°): check the height anchor" (the classes its counted misses came from, the
most first). It still replaces the technique line (the HUD budget: no new line).
"""
from __future__ import annotations

from coach import nadebias

CLASS = {"smokegrenade": "smoke", "flashbang": "flash", "molotov": "molotov", "incgrenade": "molotov", "hegrenade": "he"}
PLURAL = {"smoke": "SMOKES", "flash": "FLASHES", "molotov": "MOLOTOVS", "he": "HE GRENADES"}
OTHER = "OTHER NADES"   # rows without a known nade
PREFIX = "From your "


def of(nade: object) -> str | None:
    """The plugin's BiasClass.Of: "smoke", "flash", "molotov" (an incgrenade too), "he"; else None."""
    return CLASS.get(nade) if isinstance(nade, str) else None


def line(rows: list[dict], now: float | None, nade: object) -> str | None:
    """The plugin's BiasClass.Line: nadebias.line over `rows` of `nade`'s class; with fewer than MIN
    small misses of it, the other classes' line, "From your FLASHES: ..." before it; else None."""
    cls = of(nade)
    own = [r for r in rows if isinstance(r, dict) and of(r.get("nade")) == cls]
    if sum(nadebias.small(r) for r in nadebias.blind(own)) >= nadebias.MIN:
        return nadebias.line(own, now)
    other = [r for r in rows if isinstance(r, dict) and of(r.get("nade")) != cls]
    text = nadebias.line(other, now)
    if text is None:
        return None
    count: dict[str | None, int] = {}
    for r in nadebias.misses(other):
        count[of(r.get("nade"))] = count.get(of(r.get("nade")), 0) + 1
    names = [PLURAL[c] if c else OTHER for c in sorted(count, key=lambda c: -count[c])]   # stable: a tie, the oldest first
    return f"{PREFIX}{' and '.join(names)}: {text}"
