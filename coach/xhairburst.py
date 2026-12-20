"""The crosshair drill's long-range burst rule (idea 1797606364-4; review 1797606364: spot 30's rep 93
was a 10-shot loss with 0 headshots, spot 7 had an 8-shot USP rep (218), and a "lost" with 10 shots
got the same label as a "lost" with 1; his round 3 lesson: short bursts at about 1000u). Idea
1797771641-4 lowered RIFLE_U from 1200 to 800 u (review 1797771641: spot 25, Long A vs Long Doors at
910 u, went 0 for 8 with bursts of 5, 4, 13, 6, 6, 7 and 4 shots, and the rule never stepped in).

The plugin (XhairReplay Burst.cs) logs "burst_max", the longest run of shots with less than GAP_S
between them, and "burst_u", his ground distance when that run last grew. A burst of more than
BURST_SHOTS shots farther than RIFLE_U (PISTOL_U for a pistol, by the spot's gun, row "weapon") ends
the rep at the shot that makes it so, the 4th of a burst already at range, as result "sprayed" with
"won" false: a loss for the spot's weight and streak (coach.xhairscore.won), counted under "fails".
The HUD fits its budget: the pause's note line says "tap 1-3 at this range, then reset" where a
loss's bias note would stand, and the result picture is the loss's: no new line or flash.
`expected` mirrors the plugin's rule on a row; `checks` is the bot self-test's.
"""
from __future__ import annotations

GAP_S = 0.25           # shots closer together than this are one burst
BURST_SHOTS = 3        # a burst of more shots than this, at range, is a spray
RIFLE_U = 800.0        # ground units past which a burst fails: rifles and the rest ...
PISTOL_U = 700.0       # ... and pistols
NOTE = "tap 1\u20133 at this range, then reset"
PISTOLS = {"weapon_glock", "weapon_hkp2000", "weapon_usp_silencer", "weapon_p250", "weapon_fiveseven",
           "weapon_tec9", "weapon_cz75a", "weapon_deagle", "weapon_elite", "weapon_revolver"}


def limit(weapon: object) -> float:
    """The distance past which a burst with this gun fails."""
    return PISTOL_U if weapon in PISTOLS else RIFLE_U


def expected(r: dict) -> bool | None:
    """Whether the rule says this row's rep was sprayed: its longest burst over BURST_SHOTS and its
    distance then past the gun's limit. None: the row logs no burst (an older row)."""
    n, u = r.get("burst_max"), r.get("burst_u")
    if not isinstance(n, int) or isinstance(n, bool):
        return None
    return n > BURST_SHOTS and isinstance(u, (int, float)) and u > limit(r.get("weapon"))


def sprayed_ok(reps: list[dict]) -> bool:
    """Every rep logs its burst, and a rep is "sprayed" exactly when the rule says so; a sprayed rep
    has "won" false and at least its burst's shots."""
    rs = [r for r in reps if "result" in r]
    return bool(rs) and all(expected(r) is not None and (expected(r) == (r["result"] == "sprayed"))
                            and (r["result"] != "sprayed" or (not r.get("won") and r.get("shots", 0) >= r["burst_max"]))
                            for r in rs)


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    return [("a burst of over 3 shots past 800 u (700 u a pistol) ends the rep sprayed, its burst logged", sprayed_ok(reps))]
