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
    short: list[str] = []  # the summary's leaks
    if _ok(m, "hs_pct"):
        good.append(f"HS {m['hs_pct']:.0f}% ✓")
    if _ok(m, "adr"):
        good.append(f"ADR {m['adr']:.0f} ✓")
    if _ok(m, "moving_first_shots_pct") is False:
        bad.append({"text": f"Moving: {m['moving_first_shots_pct']:.0f}% > 15%", "drill": "strafe"})
        short.append("Moving")
    openings = (m.get("opening_win") or 0) + (m.get("opening_loss") or 0)
    if openings >= MIN_OPENINGS and _ok(m, "opening_win_pct") is False:
        bad.append({"text": f"Openings: {m['opening_win']}✓ {m['opening_loss']}✗", "drill": "peeks"})
        short.append("Openings")
    alone = m.get("untraded_deaths_with_team")
    if _ok(m, "untraded_deaths_with_team") is False:
        bad.append({"text": f"Untraded: {alone} (⇄ {m.get('deaths_traded_pct', 0):.0f}%)", "drill": "timings"})
        short.append("Untraded")
    if _ok(m, "util_dmg_per_round") is False and _ok(m, "enemies_flashed_per_round") is False:
        bad.append({"text": f"Utility: {m['util_dmg_per_round']:.0f} ✗ · ⚡ {m['enemies_flashed_per_round']:.2f} ✗", "drill": "flashes"})
        short.append("Utility")
    places = sorted((m.get("death_places") or {}).items(), key=lambda x: -x[1])[:TOP_PLACES]
    if places:
        where = ", ".join(f"{place(p)} {n}×" for p, n in places)
        bad.append({"text": f"☠ {where}", "drill": "peeks"})
    score = f"{map_name(m.get('map'))}, {m.get('kills', 0)}-{m.get('deaths', 0)}"
    if not short:
        summary = f"{score} ✓"
    else:  # the worst leak and how many more; "bad" lists them all
        more = f" +{len(short) - 1}" if len(short) > 1 else ""
        summary = f"{score}: ✗ {short[0]}{more}"
    return {"summary": summary, "good": good, "bad": bad}
