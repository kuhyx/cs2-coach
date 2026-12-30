"""The lineups drill's flashes that blind him where he threw them (review 1797711069: the
landing-view frames f02, f04, f07 and f09 were white; in chat he wrote that spot 4, "CT A Car
Bottom", flashes him). The plugin's SelfFlash.cs puts "self_blind_s" on every row: for a
flashbang, the game's own player_blind duration (seconds, 1 decimal) for his pawn at his throw
spot, in the view he had at the release (his smoke camera has moved the pawn by the burst: the
last ticks before it put him back for the game to measure, then the blind is cancelled so the
camera sees the landing); null for every other nade and a throw with no burst. Over LIMIT s the result line says
"SELF-FLASHED 2.1 s" and the chat "turn away after the throw" in red.

tags(): a lineup whose latest learn row (the exact angles: "view" learn), or blind or call row with
its aim in the lineup's landed range (coach.nadefragile), blinded him for more than LIMIT s.
coach.nadeplan serves another way of its landing group (coach.nadeways) in its place, or drops a
lone one from the session; one such throw that does not blind him clears the tag.

The self-test stages SPOT, a Dust2 flash that does not blind him (0.0 s on the bot, e2e
2026-12-22), at learn: its rows' self_blind_s is a number, no other nade's has one. Then FACE, CAR
thrown straight up (PITCH; SPOT's own burst reads 0.0 s so, and is no edge landing, which
coach.nadeedgestood's retest needs): it bursts over him in the view he threw it with, so its learn
rows blind him for more than LIMIT s, tags() takes it, and a plan over the two as one landing spot
(two ways, coach.nadeways) serves SPOT's copy, not FACE. SPOT was CT A Car Bottom until the blind was
read at the release pose: it then read 1.7 s (0.2 to 0.7 s before, read after the view had left).
"""
from __future__ import annotations

from coach import nadebig

LIMIT = 1.0                  # s: the plugin's SelfFlashS
SELF = " (self flash) (learn)"   # the staged copy's label ends so (as a learn copy, coach.nadetest.LEARN)
SPOT = "Delay Push Pop Flash From Boost"   # de_dust2's CT A Long flash, which lands about 886 u away
CAR = "Car Bottom Flash"     # its CT A flash, 186 u ahead: FACE, coach.nadeedgehelp and nadecentre throw it straight up
FACE = " (face flash) (learn)"   # CAR's copy: thrown straight up
PITCH = -89.0                # degrees: straight up, it bursts over him in the view he threw it with


def tags(rows: list[dict]) -> set[str]:
    """The labels whose latest good throw of a flashbang blinded him for more than LIMIT s: a learn
    throw (the exact angles), or a blind or call one whose aim sat in the lineup's landed range of
    its session (coach.nadefragile.in_range; review 1797862708: CT A Car Bottom blinded him 5.1 s
    on 3 of 3 blind and call throws, none at learn)."""
    from coach import nadefragile   # nadestand imports this module (nadehelp, nadeedgehelp)
    last: dict[str, float] = {}
    for r, ok in zip(rows, nadefragile.in_range(rows)):
        if (r.get("view") == "learn" or r.get("view") in ("blind", "call") and ok) and isinstance(r.get("self_blind_s"), (int, float)):
            last[str(r.get("label"))] = r["self_blind_s"]
    return {k for k, v in last.items() if v > LIMIT}


def stage(spots: list[dict]) -> list[dict]:
    """SPOT's lineup from `spots` (the map's) and CAR's thrown straight up (FACE), both at learn; none
    when the map lacks either."""
    s, car = (next((s for s in spots if s["nade"] == "flashbang" and name in s["label"]), None) for name in (SPOT, CAR))
    return [{**s, "label": s["label"] + SELF, "stage": "learn"},
            {**car, "label": car["label"] + FACE, "stage": "learn", "ang": [PITCH, car["ang"][1]]}] if s and car else []


def checks(rows: list[dict], every: list[dict] | None = None) -> list[tuple[str, bool]]:
    """`rows`: the plugin's throw rows; `every`: all of them, the promoted and weak ones too, as the
    real plan reads them (coach.nadeplan.past_rows; `rows` when None). FACE's plan goes over `every`:
    without SELF's 3rd blind landing, a promoted lap rep, its 2 left gave no landed range
    (nadefragile.CENTRED_MIN) to clear the 1.8 s of its learn throw's staged 2° drift miss (e2e 2026-12-22)."""
    burst = lambda rs: [r for r in rs if r.get("how") == "burst"]   # noqa: E731  a stuck or a timed-out throw read no blind
    rows = burst(rows)
    flash = [r for r in rows if str(r.get("label")).endswith(SELF)]
    return [("a flashbang's row says how long it blinded him at his throw spot (self_blind_s, seconds); no other nade's row has one",
             bool(flash) and all(isinstance(r.get("self_blind_s"), (int, float)) and r["self_blind_s"] >= 0 for r in flash)
             and all((r.get("nade") == "flashbang") == isinstance(r.get("self_blind_s"), (int, float)) for r in rows)),
            *face_checks(rows if every is None else burst(every)), *nadebig.checks(rows, every)]   # the one sentence: coach.nadebig


def face_checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """FACE's: `rows` the bursts, but the ones thrown with his feet off the spot: the self-test moves
    the bot 40 u left for FACE's retest (coach.nadeedgestood), a blind throw with the aim in range
    that read 1.0 s there and cleared the tag in 2 of 3 runs (e2e 2026-12-22)."""
    from coach import nadeedgestood, nadeplan, nadestand   # nadeplan, nadestand import this module
    rows = [r for r in rows if (nadestand.off(r) or 0.0) <= nadeedgestood.SAY]
    face =[r for r in rows if str(r.get("label")).endswith(FACE) and r.get("view") == "learn"]
    car = next((str(r["label"]) for r in rows if str(r.get("label")).endswith(SELF)), None)
    bad = tags(rows)
    book = [{"label": k, "nade": "flashbang", "source": "book", "side": "CT", "land": [0.0, 0.0, 0.0], "radius": 1.0}
            for k in (car, face[0]["label"] if face else None) if k]   # one landing spot: two ways
    served = {x["label"] for x in nadeplan.plan(book, rows)}
    return [(f"a flash thrown straight up blinded him over {LIMIT:g} s on the exact angles "
             f"(self_blind_s {[r.get('self_blind_s') for r in face]}): tagged self_flash, the next plan serves the other way, not it",
             bool(face) and all(isinstance(r.get("self_blind_s"), (int, float)) and r["self_blind_s"] > LIMIT for r in face)
             and face[0]["label"] in bad and served == {car})]
