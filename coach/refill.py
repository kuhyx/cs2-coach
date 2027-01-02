"""A server drill cleared with minutes left goes on elsewhere, a block with the next (coach.practice, on its end)."""
from __future__ import annotations

from collections.abc import Callable

from coach import catchup, history, leadin, nadefocus, serverdrills


def after(a: dict, ev: dict, drill: Callable[[str], dict]) -> str | list | None:
    """What starts once session `a` is logged complete: its "then", the drill again, or the next drill
    (its id). Rule DM with CS2 closed or another mode's map up: nothing, he left (coach.dmblock)."""
    if a["drill"] == "dm" and (not ev["cs2"] or ev.get("elsewhere")):
        return None
    return leadin.after(a) or again(a, ev, drill) or a["drill"]


def again(a: dict, ev: dict, drill: Callable[[str], dict]) -> list | None:
    """A server drill (serverdrills refill: peeks) that cleared every spot with the day's minutes
    not all played: the same drill again, on a map not cleared that day, for the minutes left
    (kuhy, 2026-12-18: "I finished it by successfully finishing all lost duels ... I still had like
    solid 70 minutes left ... this time could be spent practicing OTHER lost duels I had on OTHER
    MAPS and/or OTHER matches"). A block (coach.blocks) whose time is up: the next block, on
    another map than this one while one is left (the plugin would start its duels over). So does a DM
    block ended with its map (coach.dmblock), the only one of its day too. A drill on its focus map
    (coach.nadefocus: smokes) avoids none: the same map until it is mastered.
    [drill, day, minutes, maps to avoid] for start(); None: the next drill."""
    sd = serverdrills.get(a["drill"])
    cleared = bool(sd and sd.refill and a.get("server") and (ev.get("log") or {}).get("complete"))
    if not (cleared or a.get("block") or ev.get("map_done")):  # ended with its map, maybe short
        return None
    day = a.get("for") or a["date"]
    minutes = catchup.minutes(a["drill"], a.get("for"))  # a missed drill's too: it is not on today's list
    if minutes <= 0:
        return None
    if nadefocus.of(drill(a["drill"])):
        return [a["drill"], a.get("for"), minutes, []]
    done = history.cleared_maps(a["drill"], day)
    if cleared:
        return [a["drill"], a.get("for"), minutes, done] if _left(drill(a["drill"]), day) else None
    if a.get("map") and _left(drill(a["drill"]), day, a["map"]):
        done = [*done, a["map"]]
    return [a["drill"], a.get("for"), minutes, done]


def _left(d: dict, day: str, but: str | None = None) -> list[str]:
    """The drill's maps with data not cleared on plan day `day` (nor `but`)."""
    sd = serverdrills.get(d["id"])
    done = history.cleared_maps(d["id"], day)
    return [m for m in sd.maps((d.get("launch") or {}).get("maps") or []) if m not in done and m != but] if sd else []


def more(d: dict, mp: str | None, day: str) -> bool:
    """Session opt "more_maps" for a refill drill's session on `mp`: another map is left, so the plugin
    ends "complete" once this one is perfect, a lap with no miss and no spot parked (PeekReplay Park.cs). Never
    with a focus map (coach.nadefocus): what is left of the time stays on it."""
    sd = serverdrills.get(d["id"])
    return bool(sd and sd.refill and not nadefocus.of(d) and _left(d, day, mp))
