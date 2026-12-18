"""One match in plain words: what went well, what lost rounds, which drill fixes it.

coach.ingest stores the result in each match report as "verdict" (the Matches page
shows it) and sends a desktop notification for a newly analyzed match.

    {"summary": "...", "good": ["..."], "bad": [{"text": "...", "drill": "strafe"}]}

The thresholds are coach.report.TARGETS, so the dashboard's green/red cells and
these sentences agree.
"""
from __future__ import annotations

import re

from coach.report import TARGETS

MAP_NAMES = {"de_dust2": "Dust II", "de_mirage": "Mirage", "de_inferno": "Inferno", "de_nuke": "Nuke",
             "de_ancient": "Ancient", "de_anubis": "Anubis", "de_cache": "Cache", "de_overpass": "Overpass",
             "de_train": "Train", "de_vertigo": "Vertigo"}
MIN_OPENINGS = 3      # fewer opening duels than this say nothing
TOP_PLACES = 2


def map_name(m: str | None) -> str:
    return MAP_NAMES.get(m or "", (m or "?").removeprefix("de_").title())


def place(p: str) -> str:
    """'UpperTunnel' -> 'Upper Tunnel'."""
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", p)


def _ok(m: dict, key: str) -> bool | None:
    v = m.get(key)
    if not isinstance(v, (int, float)):
        return None
    target, higher, _ = TARGETS[key]
    return v >= target if higher else v <= target


def verdict(m: dict) -> dict:
    good: list[str] = []
    bad: list[dict] = []   # in the order they cost rounds most, roughly
    short: list[str] = []  # the summary's "you lose by ..." parts
    if _ok(m, "hs_pct"):
        good.append(f"Headshots {m['hs_pct']:.0f}%: your aim at the head is good.")
    if _ok(m, "adr"):
        good.append(f"ADR {m['adr']:.0f}: solid damage.")
    if _ok(m, "moving_first_shots_pct") is False:
        bad.append({"text": f"{m['moving_first_shots_pct']:.0f}% of your first shots were fired while still moving "
                            "(target 15% or less). Stop, then shoot.", "drill": "strafe"})
        short.append("shooting while still moving")
    openings = (m.get("opening_win") or 0) + (m.get("opening_loss") or 0)
    if openings >= MIN_OPENINGS and _ok(m, "opening_win_pct") is False:
        bad.append({"text": f"Opening duels: {m['opening_win']} won, {m['opening_loss']} lost. "
                            "You start those rounds a player down.", "drill": "peeks"})
        short.append("losing the first duel")
    alone = m.get("untraded_deaths_with_team")
    if _ok(m, "untraded_deaths_with_team") is False:
        bad.append({"text": f"{alone} deaths nobody traded back"
                            f" ({m.get('deaths_traded_pct', 0):.0f}% of your deaths were traded). "
                            "Peek with a teammate close enough to trade.", "drill": "timings"})
        short.append("dying alone")
    if _ok(m, "util_dmg_per_round") is False and _ok(m, "enemies_flashed_per_round") is False:
        bad.append({"text": f"Utility damage {m['util_dmg_per_round']:.0f} per round, "
                            f"{m['enemies_flashed_per_round']:.2f} enemies flashed per round. "
                            "Throw a flash or a molly before you peek.", "drill": "flashes"})
        short.append("not using utility")
    places = sorted((m.get("death_places") or {}).items(), key=lambda x: -x[1])[:TOP_PLACES]
    if places:
        where = ", ".join(f"{place(p)} {n}x" for p, n in places)
        bad.append({"text": f"You died most at {where}. The peek drill rebuilds these spots.", "drill": "peeks"})
    score = f"{map_name(m.get('map'))}, {m.get('kills', 0)}-{m.get('deaths', 0)}"
    if not short:
        summary = f"{score}: no big leak against the targets. Keep the drills going."
    else:
        lead = "Your aim isn't the problem. " if _ok(m, "hs_pct") else ""
        parts = short[0] if len(short) == 1 else ", ".join(short[:-1]) + " and " + short[-1]
        summary = f"{score}: {lead}You lose rounds by {parts}."
    return {"summary": summary, "good": good, "bad": bad}
