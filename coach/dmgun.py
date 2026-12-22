"""Rule deathmatch: one rifle per session (review 1797520982: one session was 34 AK kills,
the next 30 M4A1-S kills, so their scores and moving rates could not be compared, and the two
rifles have different accurate speeds).

The session's gun is the rifle of his first kill with one of his rifles (dm.json's guns
that are no pistol), recorded as rules["gun"] (gun_kills' dict keeps its guns in the order of
their first kill). Only that rifle and his pistols count from then on; kills with his other
rifle go to rules["lost"] by name, like any off-list gun, and the live warning says so.
Before a rifle kill (or with none in the session) all his guns count.

Since review 1797840757 one rifle counts per side (coach.dmside: AK with the Glock, M4A1-S with
the USP), each map marked with its rifle; pick() is what a map with no side known counts.

coach.review compares his DM sessions per gun (per_gun): a session with its maps marked by
rifle counts once per rifle, by those maps (rifles()); sessions from before rules["gun"]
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


def rifles(rules: dict) -> dict[str, dict]:
    """A session with maps marked by rifle (coach.dmside): {rifle: {"score": its maps' counted
    kills per 10 live minutes, "moving": their moving first shots %}}; {} for older sessions."""
    out: dict[str, list[dict]] = {}
    for m in rules.get("maps") or []:
        if m.get("gun") and m.get("min"):
            out.setdefault(m["gun"], []).append(m)
    return {g: {"score": round(sum(m.get("counted", 0) for m in ms) * 10 / sum(m["min"] for m in ms), 1),
                "moving": _moving(ms)} for g, ms in out.items()}


def _moving(ms: list[dict]) -> float | None:
    """Moving first shots % over these maps, weighted by their first shots."""
    n = [(m["first_shots"], m["moving_pct"]) for m in ms if m.get("first_shots") and m.get("moving_pct") is not None]
    return round(sum(k * p for k, p in n) / sum(k for k, _ in n), 1) if n else None


def per_gun(h: list[dict]) -> list[str]:
    """One line per gun over his scored DM sessions: how many, the score first to last, and
    the mean moving first shots, so sessions are compared on the same rifle."""
    by: dict[str, list[dict]] = {}
    for x in h:
        ev = x.get("evidence") or {}
        if not isinstance(rules := ev.get("rules"), dict) or ev.get("score") is None:
            continue
        if split := rifles(rules):  # one rifle per side (coach.dmside): his maps split by rifle
            for gun, r in split.items():
                by.setdefault(gun, []).append(r)
        elif gun := of(rules):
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
