"""The lineups drill's flashes that blind him where he threw them (review 1797711069: the
landing-view frames f02, f04, f07 and f09 were white; in chat he wrote that spot 4, "CT A Car
Bottom", flashes him). The plugin's SelfFlash.cs puts "self_blind_s" on every row: for a
flashbang, the game's own player_blind duration (seconds, 1 decimal) for his pawn at his throw
spot, in the view he had at the release (his smoke camera has moved the pawn by the burst: the
last ticks before it put him back for the game to measure, then the blind is cancelled so the
camera sees the landing); null for every other nade and a throw with no burst. Over LIMIT s the result line says
"SELF-FLASHED 2.1 s" and the chat "turn away after the throw" in red.

tags(): a lineup whose latest learn row (the exact angles: "view" learn) blinded him for more than
LIMIT s. coach.nadeplan serves another way of its landing group (coach.nadeways) in its place, or
drops a lone one from the session; one learn throw that does not blind him clears the tag.

The self-test stages SPOT, the Dust2 flash he complained about, at learn: its rows' self_blind_s
is a number, no other nade's has one.
"""
from __future__ import annotations

LIMIT = 1.0                  # s: the plugin's SelfFlashS
SELF = " (self flash) (learn)"   # the staged copy's label ends so (as a learn copy, coach.nadetest.LEARN)
SPOT = "Car Bottom Flash"    # de_dust2's CT A flash, which lands about 186 u ahead of him


def tags(rows: list[dict]) -> set[str]:
    """The labels whose latest learn throw of a flashbang blinded him for more than LIMIT s."""
    last: dict[str, float] = {}
    for r in rows:
        if r.get("view") == "learn" and isinstance(r.get("self_blind_s"), (int, float)):
            last[str(r.get("label"))] = r["self_blind_s"]
    return {k for k, v in last.items() if v > LIMIT}


def stage(spots: list[dict]) -> list[dict]:
    """SPOT's lineup from `spots` (the map's), staged at learn; none when the map has none."""
    s = next((s for s in spots if s["nade"] == "flashbang" and SPOT in s["label"]), None)
    return [{**s, "label": s["label"] + SELF, "stage": "learn"}] if s else []


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the plugin's throw rows."""
    rows = [r for r in rows if r.get("how") == "burst"]   # a stuck or a timed-out throw read no blind
    flash = [r for r in rows if str(r.get("label")).endswith(SELF)]
    return [("a flashbang's row says how long it blinded him at his throw spot (self_blind_s, seconds); no other nade's row has one",
             bool(flash) and all(isinstance(r.get("self_blind_s"), (int, float)) and r["self_blind_s"] >= 0 for r in flash)
             and all((r.get("nade") == "flashbang") == isinstance(r.get("self_blind_s"), (int, float)) for r in rows))]
