"""A jump the server held is no throw of his (review 1797770120: rows 10, 11, 13 and 15 of T A Site,
a jumpthrow: the jump pressed within 94 ms of the release, yet 0 u/s up; 4 misses and a SAME MISS AGAIN
put on him for what he said in chat: "I have to move around first before I can jump", "when i crouch i
am stuck").

The plugin (NadeDrill Held.cs) settles him after each place: LIFT u over the floor under him, falling,
walking again the next tick; his state at the place and 0.2 s on goes on the throw's row ("placed":
{"at", "later": {"move", "ground", "ground_ent", "duck", "ducked"}, "floor", "jump"}). A jumpthrow
lineup's throw with the jump pressed within MS of the release, under VZ up and his feet not up RISE
was held by the server: a row {"event": "jump_blocked", "spot", "label", "level", "try", "jump_ms",
"vz", "rise", "placed"} with no "landed" (no score, no miss, no try, no help ladder, Drift, SameMiss or
Bias), the HUD's one sentence TEXT, and he is placed again on the same try.

Self-test: stage() is a jumpthrow copy of the first spot whose first throw the plugin fakes held. The
bot cannot press jump or crouch: 0.3 s after each place the plugin kicks it up KICK_VZ (a Teleport
velocity the game's movement must carry), its rise and speed 0.05 s on are the row's placed "jump";
the crouch is checked through the duck state 0.2 s after the place.
"""
from __future__ import annotations

from coach import nadeplaced, nadevz

MS, VZ, RISE, LIFT, KICK_VZ = 150.0, 50.0, 2.0, 2.0, 200.0   # the plugin's Held.Ms, Vz, Rise, Lift, KickVz
HELD = " (held)"   # the staged copy's label ends so (Held.Test)
TEXT = "THE SERVER HELD YOU: not your throw, again"
EVENT = "jump_blocked"


def stage(first: dict) -> dict:
    """The first spot again as a jumpthrow, its first throw held; his landed speed range staged so the self-test's
    speed is inside it (coach.nadevz.inside)."""
    return {**first, "label": first["label"] + HELD, "how": "jumpthrow", "vz_ok": nadevz.TEST_IN}


def blocked(rows: list[dict]) -> list[dict]:
    """The rows of throws the server held."""
    return [r for r in rows if isinstance(r, dict) and r.get("event") == EVENT]


def count(rows: list[dict]) -> int:
    """How many throws the server held (the review's throws)."""
    return len(blocked(rows))


def free(placed: object) -> bool:
    """A row's "placed": 0.2 s after the place walking, on the ground, not ducked."""
    later = placed.get("later") if isinstance(placed, dict) else None
    return isinstance(later, dict) and later.get("move") == "WALK/WALK" and later.get("ground") is True \
        and later.get("ground_ent") is True and (later.get("duck") or 0) < 0.01 and not later.get("ducked")


def jumped(placed: object) -> bool:
    """The bot's kick 0.3 s after the place carried it up: over 1 u up and over 100 u/s up."""
    j = placed.get("jump") if isinstance(placed, dict) else None
    return isinstance(j, list) and len(j) == 2 and j[0] > 1.0 and j[1] > 100.0


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """`reps`: every row of the self-test, in order."""
    held = blocked(reps)
    after = [next((r for r in reps[reps.index(h) + 1:] if "landed" in r and r.get("label") == h.get("label")), None) for h in held]
    throws = [r for r in reps if "landed" in r and r.get("how") != "stuck"]
    return [("the staged jumpthrow's held throw (jump pressed, 0 u/s up, not risen) was no throw: one jump_blocked row, no landed, "
             "then the same spot thrown on the same level and try",
             len(held) == 1 and str(held[0].get("label")).endswith(HELD) and "landed" not in held[0] and "result" not in held[0]
             and held[0].get("vz") == 0 and after[0] is not None and after[0].get("level") == held[0].get("level")
             and (held[0].get("try") != 0 or after[0].get("first") is True)),
            ("every throw's row says he was walking, on the ground, not ducked 0.2 s after the place, and the bot's kick up carried",
             bool(throws) and all(free(r.get("placed")) and jumped(r.get("placed")) for r in throws)),
            *nadevz.inside(reps, HELD), *nadeplaced.checks(reps, HELD)]
