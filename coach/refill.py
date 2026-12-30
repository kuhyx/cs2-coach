"""A server drill cleared with minutes left goes on elsewhere, a block with the next (coach.practice, on its end)."""
from __future__ import annotations

from collections.abc import Callable
from datetime import date

from coach import history, serverdrills
from coach import today as plan


def after(a: dict, ev: dict, drill: Callable[[str], dict]) -> str | list | None:
    """What starts once session `a` is logged complete: its "then", the drill again, or the next drill
    (its id). Rule DM with CS2 closed or another mode's map up: nothing, he left (coach.dmblock)."""
    if a["drill"] == "dm" and (not ev["cs2"] or ev.get("elsewhere")):
        return None
    return a.get("then") or again(a, ev, drill) or a["drill"]


def again(a: dict, ev: dict, drill: Callable[[str], dict]) -> list | None:
    """A server drill (serverdrills refill: peeks) that cleared every spot with the day's minutes
    not all played: the same drill again, on a map not cleared that day, for the minutes left
    (kuhy, 2026-12-18: "I finished it by successfully finishing all lost duels ... I still had like
    solid 70 minutes left ... this time could be spent practicing OTHER lost duels I had on OTHER
    MAPS and/or OTHER matches"). A block (coach.blocks) whose time is up: the next block, on
    another map than this one while one is left (the plugin would start its duels over). So does a DM
    block ended with its map (coach.dmblock), the only one of its day too.
    [drill, day, minutes, maps to avoid] for start(); None: the next drill."""
    sd = serverdrills.get(a["drill"])
    cleared = bool(sd and sd.refill and a.get("server") and (ev.get("log") or {}).get("complete"))
    if not (cleared or a.get("block") or ev.get("map_done")):  # ended with its map, maybe short
        return None
    day = a.get("for") or a["date"]
    it = next((i for i in plan.today(date.fromisoformat(day))["items"] if i["drill"] == a["drill"]), None)
    if not it or it["drilled"] or it["minutes"] <= 0:
        return None
    done = history.cleared_maps(a["drill"], day)
    if cleared:
        return [a["drill"], a.get("for"), it["minutes"], done] if _left(drill(a["drill"]), day) else None
    if a.get("map") and _left(drill(a["drill"]), day, a["map"]):
        done = [*done, a["map"]]
    return [a["drill"], a.get("for"), it["minutes"], done]


def _left(d: dict, day: str, but: str | None = None) -> list[str]:
    """The drill's maps with data not cleared on plan day `day` (nor `but`)."""
    sd = serverdrills.get(d["id"])
    done = history.cleared_maps(d["id"], day)
    return [m for m in sd.maps((d.get("launch") or {}).get("maps") or []) if m not in done and m != but] if sd else []


def more(d: dict, mp: str | None, day: str) -> bool:
    """Session opt "more_maps" for a refill drill's session on `mp`: another map is left, so the plugin
    ends "complete" once this one's first lap is cleared, instead of its laps (PeekReplay Model.cs)."""
    sd = serverdrills.get(d["id"])
    return bool(sd and sd.refill and _left(d, day, mp))
