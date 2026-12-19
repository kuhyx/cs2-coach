"""The grenades he died holding, onto each peek spot (idea 1797709033577-0, round review 1797709033577: round 3,
"I did not use a flash at all I could have flashed and peek"; 3 of his 12 deaths that match with unused utility).

coach.matchflags' flagged_rounds carry "held": the grenades still in his inventory a tick before the death
(coach.deathctx). coach.peekreplay.spots tags each lost duel with them by its tick (a duel with no flag: none),
and replay_spot puts them on the spot's "me" as weapon classnames, "nades": PeekReplay's Place gives them next
to the match gun (PeekReplay.Nades.cs). Decoys are no utility here (coach.deathctx leaves them out too).
"""
from __future__ import annotations

CLASS = {"flashbang": "weapon_flashbang", "smoke": "weapon_smokegrenade", "HE": "weapon_hegrenade",
         "molotov": "weapon_molotov", "incendiary": "weapon_incgrenade"}


def held(match: dict) -> dict[int, list[str]]:
    """Death tick -> the grenades he held then, as classnames (only the flagged deaths have them)."""
    out = {}
    for f in match.get("flagged_rounds") or []:
        if isinstance(f.get("death_tick"), int):
            out[f["death_tick"]] = [CLASS[n] for n in f.get("held") or [] if n in CLASS]
    return out


def traced(match: dict) -> list[dict]:
    """The match's lost duels with a trace, each with "held": his grenades at that death ([] when not flagged)."""
    h = held(match)
    return [d | {"held": h.get(int(d.get("tick") or 0), [])} for d in match.get("lost_duels") or []
            if (d.get("trace") or {}).get("frames")]
