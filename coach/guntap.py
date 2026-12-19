"""How many hits kill the drills' bot: one table for every drill that scores a kill by its shots.

The bot always stays at full strength (kuhy, 2026-12-19 22:12: "max hp and armor and helmet eand
evetrytihng always for enemy, just make sure that drills are awarte of that and dont give bullshit
rules"): 100 HP, 100 armor and a helmet (Game.Sturdy). So a head hit does not do 4x the gun's
damage: the helmet takes the armor ratio off it, and the range takes its falloff off too. CS rules:

    raw = damage * hitgroup * range_mod ** (distance / 500)
    health = raw * armor_ratio / 2           (armor and helmet worn)
    armor loses (raw - health) / 2, and with less armor left than that, health = raw - 2 * armor

Calibrated on strafedrill/results.jsonl, the first hit on the head against the helmeted bot (game
damage, 3D units): AK-47 107 at 743, 108 at 743, 106 at 1184; Famas 81 at 421; CZ75 80-83 at 200;
the P250 about 97 and the USP-S about 70 at point blank (PeekReplay.Follow.cs). The AK-47's 140 at
508 and 135 at 1595 are from before the bot wore armor. The CZ75's armor ratio (1.3) and range
modifier are the measured ones, the other guns have their game values. The M4A1-S is the CS2 one
(33 damage), the one value here not measured.

head_hits(weapon, dist) and body_hits(weapon, dist) are the hits that kill from full health
(chest: stomach and legs are other hitgroups); a weapon the table lacks (a shotgun, a knife) is a
ValueError, never a guess. shots_allowed adds SLACK misses to head_hits, and doable says whether
a drill that wants a head kill can ask for it: no more than MAX_HEAD head hits.
"""
from __future__ import annotations

HEALTH = 100
ARMOR = 100
HEAD = 4.0
SLACK = 2        # shots over the head hits a rep may take (a miss or two, not a spray)
MAX_HEAD = 3     # a spot needing more head hits than this is a spray, not a duel to train

# weapon: (damage, armor ratio, range modifier)
GUNS: dict[str, tuple[float, float, float]] = {
    "ak47": (36, 1.55, 0.98), "m4a1": (33, 1.4, 0.97), "m4a1_silencer": (33, 1.4, 0.99),
    "famas": (30, 1.4, 0.96), "galilar": (30, 1.55, 0.98), "aug": (28, 1.8, 0.98),
    "sg556": (30, 2.0, 0.998), "awp": (115, 1.95, 0.99), "ssg08": (88, 1.7, 0.99),
    "scar20": (80, 1.65, 0.99), "g3sg1": (80, 1.65, 0.99), "m249": (32, 1.6, 0.97),
    "negev": (35, 1.5, 0.97),
    "deagle": (63, 1.864, 0.93), "revolver": (86, 1.864, 0.93), "glock": (30, 1.0, 0.85),
    "hkp2000": (35, 1.01, 0.79), "usp_silencer": (35, 1.01, 0.79), "p250": (38, 1.28, 0.9),
    "fiveseven": (32, 1.5, 0.85), "tec9": (33, 1.8, 0.9), "cz75a": (31, 1.3, 0.99),
    "elite": (38, 1.15, 0.79),
    "mp9": (26, 1.2, 0.87), "mac10": (29, 1.15, 0.82), "mp7": (29, 1.5, 0.86),
    "mp5sd": (27, 1.25, 0.84), "ump45": (35, 1.3, 0.82), "p90": (26, 1.38, 0.86),
    "bizon": (27, 1.15, 0.8),
}


def gun(weapon: str) -> tuple[float, float, float]:
    name = weapon.removeprefix("weapon_")
    if name not in GUNS:
        raise ValueError(f"no damage for {weapon!r}")
    return GUNS[name]


def hit_damage(weapon: str, dist: float, mult: float, armor: float = ARMOR) -> tuple[int, float]:
    """(health lost, armor left) for one hit of hitgroup multiplier mult on the armored bot."""
    dmg, ratio, rng = gun(weapon)
    raw = dmg * mult * rng ** (max(dist, 0.0) / 500)
    health = raw * ratio / 2
    lost = (raw - health) / 2
    if lost > armor:
        health, lost = raw - armor * 2, armor
    return int(health), armor - lost


def hits(weapon: str, dist: float, mult: float) -> int:
    health, armor, n = HEALTH, float(ARMOR), 0
    while health > 0:
        hurt, armor = hit_damage(weapon, dist, mult, armor)
        health, n = health - max(hurt, 1), n + 1
    return n


def head_hits(weapon: str, dist: float) -> int:
    """Head hits that kill the bot (100 HP, 100 armor, helmet) at dist units."""
    return hits(weapon, dist, HEAD)


def body_hits(weapon: str, dist: float) -> int:
    """Chest hits that kill him."""
    return hits(weapon, dist, 1.0)


def shots_allowed(weapon: str, dist: float) -> int:
    """The shots a rep for a head kill may take: the head hits and SLACK more."""
    return head_hits(weapon, dist) + SLACK


def doable(weapon: str, dist: float) -> bool:
    return head_hits(weapon, dist) <= MAX_HEAD
