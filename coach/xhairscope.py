"""An AWP or Scout rep starts scoped (idea 1797606364-1; review 1797606364: 24 AWP reps made 1 kill;
spot 6 had 14 height fails of 25 to 117 u LOW with 0 shots, spot 25 went 0 for 12, and in f03 he fires
the AWP unscoped with no crosshair on screen: the plugin judged a crosshair he could not see).

The plugin (XhairReplay.Scope.cs) forces zoom level 1 on a sniper's gun when the draw ends, before
the clock starts, and judges height only while he is scoped. A shot with no scoped tick within 0.1 s
before it ends the rep as "noscope", a loss for the spot (never "won", even if the shot killed), the
note line says "scope first: no crosshair unscoped". HUD budget: no new line; the note is the line a
result's note already uses. Rows of a sniper rep (weapon_awp, weapon_ssg08) add "scoped" (false only on
a "noscope"; null on a gun with no scope) and "scope_forced" (zoom level 1 forced at its start).
"""
from __future__ import annotations

SNIPERS = ("weapon_awp", "weapon_ssg08")
NOTE = "scope first: no crosshair unscoped"


def sniper(r: dict) -> bool:
    return r.get("weapon") in SNIPERS


def noscope(r: dict) -> bool:
    return r.get("result") == "noscope"


def scope_ok(reps: list[dict]) -> bool:
    """Some row has the "scoped" key (the plugin logs it on every rep, null on a gun with no scope); a sniper
    rep logs "scoped" and "scope_forced" (bool), a gun with no scope logs null, and a "noscope" row is
    scoped false, not won and judged on no height. No sniper rep at all is fine."""
    if not any("scoped" in r for r in reps):
        return False
    for r in (r for r in reps if "result" in r):
        if not sniper(r):
            if r.get("scoped") is not None:
                return False
        elif not (isinstance(r.get("scoped"), bool) and isinstance(r.get("scope_forced"), bool)):
            return False
        elif noscope(r) and (r["scoped"] or r.get("won") or r.get("height_off") is not None):
            return False
        elif not noscope(r) and not r["scoped"]:
            return False
    return True


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    return [("an AWP or Scout rep starts scoped; an unscoped shot is a lost 'noscope' (null on other guns)", scope_ok(reps))]
