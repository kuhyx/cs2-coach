"""Rule deathmatch: one rifle per session (review 1797520982: one session was 34 AK kills,
the next 30 M4A1-S kills, so their scores and moving rates could not be compared, and the two
rifles have different accurate speeds).

The session's gun is the rifle of his first kill with one of his rifles (dm.json's guns
that are no pistol), recorded as rules["gun"] (gun_kills' dict keeps its guns in the order of
their first kill). Only that rifle and his pistols count from then on; kills with his other
rifle go to rules["lost"] by name, like any off-list gun, and the live warning says so.
Before a rifle kill (or with none in the session) all his guns count.

coach.review compares his DM sessions per gun (per_gun): sessions from before rules["gun"]
take the rifle with most of their kills, "mixed" when no rifle had GUN_SHARE % of them.
"""
from __future__ import annotations

import statistics

PISTOLS = {f"weapon_{w}" for w in ("glock", "hkp2000", "usp_silencer", "p250", "fiveseven", "tec9",
                                   "cz75a", "deagle", "elite", "revolver")}
GUN_SHARE = 80.0              # % of an old session's rifle kills with one rifle: that was its gun
MIXED = "mixed"


def pick(by: dict, guns: list[str]) -> tuple[str | None, set[str]]:
    """(the session's rifle, the guns that count): the first of his rifles he killed with and
    his pistols; no rifle kill yet: None and all his guns (`by`: gun_kills, in kill order)."""
    gun = next((g for g in by if g in guns and g not in PISTOLS), None)
    return gun, ({gun} | (set(guns) & PISTOLS) if gun else set(guns))


def of(rules: dict) -> str | None:
    """A judged session's gun: rules["gun"], else (older sessions) the rifle with GUN_SHARE %
    of its rifle kills, MIXED if none had, None with no rifle kill."""
    if gun := rules.get("gun"):
        return gun
    rifles = {g: n for g, n in (rules.get("by_gun") or {}).items() if g.startswith("weapon_") and g not in PISTOLS}
    if not (total := sum(rifles.values())):
        return None
    gun = max(rifles, key=lambda g: rifles[g])
    return gun if 100 * rifles[gun] >= GUN_SHARE * total else MIXED


def per_gun(h: list[dict]) -> list[str]:
    """One line per gun over his scored DM sessions: how many, the score first to last, and
    the mean moving first shots, so sessions are compared on the same rifle."""
    by: dict[str, list[dict]] = {}
    for x in h:
        ev = x.get("evidence") or {}
        if isinstance(rules := ev.get("rules"), dict) and ev.get("score") is not None and (gun := of(rules)):
            by.setdefault(gun, []).append({"score": ev["score"], "moving": rules.get("moving_pct")})
    out = []
    for gun, rs in by.items():
        scores = [r["score"] for r in rs]
        line = f"{gun.removeprefix('weapon_')}: {len(rs)} session(s), score {scores[0]}"
        line += f" to {scores[-1]}" if len(scores) > 1 else ""
        if moving := [r["moving"] for r in rs if r["moving"] is not None]:
            line += f", moving first shots {statistics.mean(moving):.1f} %"
        out.append(line)
    return ["per gun: " + "; ".join(out)] if out else []
