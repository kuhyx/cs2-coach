"""Rule deathmatch, live: the gun warning on spawn (review 1797522606: at t=251.7 he spawned
with a Galil on Dust II, and "Not your gun" came only after a kill with it was lost).

coach.dmdrill.judge keeps rules["in_hand"] = {"gun", "since"}: the gun in his hands in the last
GSI post, him alive (health above 0) on the live map, and the post that run of it began at.
coach.dmhint.hint shows warn() first on the lock's strip: a primary that is none of his guns
(the rifle of his side now, coach.dmside) in his hands for more than
HOLD_S says "Not your gun: buy AK/M4A1-S" at once, no kill needed; it clears as the gun changes.
"""
from __future__ import annotations

from coach.dmgun import PISTOLS
from coach.session_math import on_live

HOLD_S = 3.0                  # s an off-list primary in his hands before the warning
SIDE = PISTOLS | {f"weapon_{w}" for w in ("taser", "c4", "hegrenade", "flashbang", "smokegrenade", "molotov",
                                          "incgrenade", "decoy", "healthshot", "tagrenade", "breachcharge")}
NAMES = {"weapon_ak47": "AK", "weapon_m4a1": "M4A4", "weapon_m4a1_silencer": "M4A1-S"}


def primary(gun: str) -> bool:
    """A primary weapon: no pistol, knife, grenade, zeus or bomb."""
    return gun not in SIDE and "knife" not in gun and "bayonet" not in gun


def in_hand(a: dict, samples: list[dict]) -> dict | None:
    """{"gun", "since"}: the gun in his hands in the last post and when that run of it began;
    None when he is dead, watching another player, off the live map or never held one. A post
    of his with no gun (mid switch) keeps the run."""
    run: dict | None = None
    for s in samples:
        if not (on_live(a, s) and s.get("me") and s.get("hp") != 0):
            run = None
        elif (g := s.get("gun")) and (not run or run["gun"] != g):
            run = {"gun": g, "since": s["t"]}
    return run


def warn(rules: dict, now: float) -> str | None:
    """"Not your gun: buy AK/M4A1-S" with an off-list primary in his hands over HOLD_S, else None."""
    return "Not your gun: buy " + b if (b := buy(rules, now)) else None


def buy(rules: dict, now: float) -> str | None:
    """The guns warn() names, "AK/M4A1-S" (the strip over CS2 says "BUY AK/M4A1-S", tools/dmstrip.py), else None."""
    if not (h := rules.get("in_hand")) or now - h["since"] <= HOLD_S or not primary(h["gun"]):
        return None
    guns = rules.get("guns") or []
    mine = [rules["gun"]] + [g for g in guns if g in PISTOLS] if rules.get("gun") else guns
    if not mine or h["gun"] in mine:
        return None
    want = [g for g in mine if primary(g)] or mine
    return "/".join(NAMES.get(g, g.removeprefix("weapon_")) for g in want)
