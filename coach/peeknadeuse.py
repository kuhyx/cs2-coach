"""Duels he lost holding a flash or a molly: throw it, then win (plugins/PeekReplay/PeekReplay.Nades.cs), [1797709033577-0].

Round review 1797709033577 (round 3): "I did not use a flash at all I could have flashed and peek"; 3 of his 12 deaths
that match had unused utility. coach.peeknades puts the grenades he died holding on each spot ("nades"); the plugin
gives them next to the match gun. A spot whose nades hold a flash or a molly is a nade spot ("nade_spot"): until the bot
first sees him he may hold a grenade (the gun lock waits). A throw is useful ("nade_useful") when, before the bot's first
shot, a flash blinds the bot BLIND_MIN_S or more ("blind_s") or a molly's fire hurts him. Dying there with nothing thrown
is NADE_UNUSED, a loss; a win there counts only after a useful throw. Every row logs "nade_spot", "nades", "nade_used",
"nade_kind", "nade_t", "nade_land", "nade_useful", "blind_s", "throw_to_contact_s" and "throw_rearm_s" (the throw to the
gun in hand; Gun.cs's "rearm_s" is the lock's put-back). The self-test stages one rep, after the miss one, as a nade
spot with a flashbang burst in front of the bot ("test_nade").
"""
from __future__ import annotations

NADE_UNUSED = "nade_unused"
DUEL_NADES = ("weapon_flashbang", "weapon_molotov", "weapon_incgrenade")  # Nades.cs DuelNades
BLIND_MIN_S = 1.0  # Nades.cs BlindMinS
FIELDS = ("nade_spot", "nades", "nade_used", "nade_kind", "nade_t", "nade_land", "nade_useful", "blind_s",
          "throw_to_contact_s", "throw_rearm_s")
LOGGED = "every rep logs nade_spot, nades, nade_used, nade_useful, blind_s, throw_to_contact_s and throw_rearm_s"
RULE = (f"on a nade spot a death with nothing thrown was {NADE_UNUSED} (a loss) and a win counted only after a useful "
        "throw; nowhere else either")
STAGED = f"the staged nade rep's flash blinded the bot {BLIND_MIN_S:.0f} s or more: a useful throw"
MANY = (RULE, STAGED)


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _row(r: dict) -> bool:
    if not all(k in r for k in FIELDS) or not isinstance(r["nades"], list):
        return False
    used = r["nade_used"] is True
    timed = all((r[k] is None or _num(r[k])) for k in ("blind_s", "throw_to_contact_s", "throw_rearm_s", "nade_t"))
    return timed and (used or r["nade_useful"] is False and r["throw_rearm_s"] is None and r["nade_t"] is None)


def _ruled(r: dict) -> bool:
    if r.get("result") == NADE_UNUSED:
        return r.get("nade_spot") is True and r.get("nade_used") is False and r.get("counted") is False
    if r.get("nade_spot") is True and r.get("result") == "lost":
        return r.get("nade_used") is True
    return not (r.get("counted") is True and r.get("nade_spot") is True and r.get("nade_useful") is not True)


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    taken = [r for r in reps if "nade_spot" in r]
    return [(LOGGED, bool(taken) and all(_row(r) for r in taken)),
            (RULE, bool(taken) and all(_ruled(r) for r in taken)),
            (STAGED, any(r.get("test_nade") is True and r.get("nade_useful") is True and (r.get("blind_s") or 0) >= BLIND_MIN_S
                         for r in reps))]
