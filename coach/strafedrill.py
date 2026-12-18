"""Counter-strafe drill on our own server, at kuhy's own duel spots.

Each lost duel with a demo trace gives a spot: where he stood when the killer opened
fire, where the killer stood, and their guns. The StrafeDrill plugin puts him on his
spot with his gun and tells him to strafe (A-D). At a random moment while he moves, a
bot comes in where his killer came from: it starts where the killer was up to WALK_S
before contact (out of the action, no spawn next to him) and walks the killer's own path
from the demo trace (16 a second) to where the killer stood at contact, then fights back
after the killer's reaction time (at once if it sees him on the way).
The plugin reads his speed at his first shot. Moving means faster than MOVING_FRACTION
of the gun's top speed (the same rule as coach.analyze, so the drill and his demos agree).
It reads his A/D keys too: a counter-strafe is a press of the key against his way (while
above the limit) at most 150 ms before the shot (review 1797518682-0: by speed alone a
release that slowed fast passed, 39 % counter against 14.8 % in his key log).

Plugin rows in csgo/strafedrill/results.jsonl:

    {"t", "session", "map", "spot", "label", "result", "won", "speed": float|null, "limit",
     "moving": bool|null, "stop": "counter|release|still|moving"|null, "speed_stop" (the same
     by speed alone, the rule before), "tap_ms": ms from the last counter tap to the shot|null,
     "taps": counter taps in the rep, "over": u/s over the limit at the moving shot|null,
     "early_ms": about how many ms too early it was, by how fast he was slowing in the last ticks
     (null: not slowing; a close pistol shot too soon after moving: short of the 60 ms), "up_ms":
     ms from letting go of the key of his way to the first shot|null (near misses, review
     1797518682-2: fails at 75, 83.6 and 88.6 against 73.1 only said MOVING), "react_s": float|null,
     "prefire", "head": his first hit was on the head, "first_hit": where it landed (head, neck,
     chest, stomach, arm, leg, body)|null, "long": the spot is LONG units or more (the HUD then says
     "first bullet: CHEST"; review 1797518682-4: at 884+ units 9 of 19 wins began with a body hit),
     "clean": a win under 0.5 s with a head first hit, not from standing still (still, or a
     release at 0 u/s; only a clean win lowers the spot's weight), "shown_fast_ms": ms from his
     last speed above the limit to the bot coming in (at most 300: he only comes while kuhy
     strafes, review 1797518682-1)|null, "dmg_taken", "dmg_dealt", "first_hit_dmg", "saw", "bot_hp_end",
     "bot_react_s", "weight", "dist", "weapon", "secs", "away": ["idle"|"scoreboard", ...]|null (the
     rep's pauses), "away_s": their seconds|null, "streak": moving fails in a row at this close pistol
     spot before the rep, "held_s": the bot came this much later (streak 2+)|null, "trail": u/s every
     50 ms over the 0.3 s to a close pistol moving shot|null}
    {"t", "session", "map", "event": "complete|timeup", "reps", "spots"}
result: won, lost, moving (a shot on the move), parked (stood still 1.5 s once the bot was
due), trade (won with half his HP gone), prefire (first hit under 0.12 s: no win),
timeout_unseen (the bot never saw him), timeout_alive (it did; nobody died).
Away (review 1797518682-3: the Esc menu and scoreboard made a 21.9 s unseen timeout): before the
bot shows, no input for 3 s (no key, his view still) or the scoreboard held pauses the rep and the
clock; no row and no weight for it. His next input starts the same spot again; with no input at
all he is away, not parked. The rep's row then has "away" and "away_s".
Close pistol streak (review 1797518682-5: Underpass, CZ, 62.6, 123, 75.4 u/s as the spot
repeated): after 2 moving fails in a row there the HUD shows that trail, the bot comes 1 s later.

score() gives counter_pct (the drill metric, kuhy's pick 1797508443-0): of the reps with a
first shot or parked, the share whose first shot was a counter-strafe (the other key
tapped in the 150 ms before it, under the limit at the shot). The gate also needs moving_pct
<= MOVING_MAX and release_pct <= RELEASE_MAX (a stop by letting go of the key: under the limit
at the shot, but the slow stop that slides into a moving shot under pressure; one fired while
still sliding is already a moving shot, the plugin reads his speed); past either, counter_pct
counts at most COUNTER_CAP (session_math.counter_gate).

    python -m coach.strafedrill          # write data/strafe/strafe_<map>.json
"""
from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path

from coach import setups
from coach.analyze import MAX_SPEED, MOVING_FRACTION
from coach.paths import ROOT
from coach.session_math import COUNTER_CAP, MOVING_MAX, RELEASE_MAX, counter_gate
from coach.peekreplay import RIFLES, _side, keys_cfg, pretty, reaction
from coach.xhairreplay import TEST_MAP, _at, aim, median, test_spots

OUT = ROOT / "data" / "strafe"
CLIENT_CFG = "cs2coach_strafe"
WALK_S = 4.0         # the killer's path in, at most this long before contact
MIN_REPS = 10        # reps with a shot before moving_pct counts (unless the session ended)
LONG = 850           # a spot this far (units) or more is long: the plugin's LongDist
CLOSE = 300          # a pistol spot nearer than this is close (Spot.ClosePistol): fails repeat it
PISTOLS = {"glock", "usp_silencer", "hkp2000", "p250", "fiveseven", "tec9", "cz75a", "deagle", "elite", "revolver"}


def limit(weapon: str) -> float:
    """Speed (units/s) above which a shot with `weapon` (weapon_ classname) counts as moving."""
    return round(MAX_SPEED.get(weapon.removeprefix("weapon_"), 230) * MOVING_FRACTION, 1)


def spot(d: dict, mp: str) -> dict | None:
    """One lost duel with a trace as a strafe spot (at contact: the killer's first shot)."""
    tr = d.get("trace") or {}
    frames = tr.get("frames") or []
    if len(frames) < 2:
        return None
    shots = sorted(t for t in tr.get("killer_shots") or [] if t >= frames[0]["t"])
    contact = shots[0] if shots else frames[-1]["t"]
    f = _at(frames, contact)
    walk = [fr for fr in frames if contact - WALK_S <= fr["t"] <= f["t"]]
    x, y, z = f["me"][:3]
    kx, ky, kz, kyaw, kpitch = f["killer"]
    yaw, pitch = aim([x, y, z], [kx, ky, kz])  # facing him, so he strafes across his line
    me = _side(tr.get("me") or {}, None)
    me_d, killer_d = d.get("me") or {}, d.get("enemy") or {}
    return {
        "map": mp, "round": d.get("round"),
        "label": f"{pretty(me_d.get('place'))} vs {pretty(killer_d.get('place'))}",
        "me": me | {"pos": [x, y, z], "ang": [round(pitch, 1), round(yaw, 1)]},
        "killer": _side(tr.get("killer") or {}, d.get("weapon")) | {"pos": [kx, ky, kz], "ang": [kpitch, kyaw]},
        "killer_frames": [[round(fr["t"] - walk[0]["t"], 3), *fr["killer"]] for fr in walk] if len(walk) > 1 else [],
        "dist": round(math.dist((x, y, z), (kx, ky, kz))),
        "limit": limit(me["weapon"]), "react_s": reaction(frames, contact),
    }


def spots(matches: list[dict]) -> dict[str, list[dict]]:
    """map -> spots, every lost duel once, the nearest first."""
    out: dict[str, list[dict]] = {}
    for m in matches:
        mp = m.get("map")
        for d in m.get("lost_duels") or []:
            if mp and (s := spot(d, mp)):
                out.setdefault(mp, []).append(s)
    return {mp: sorted(ss, key=lambda s: s["dist"]) for mp, ss in out.items()}


def spot_file(mp: str, folder: Path = OUT) -> Path:
    return folder / f"strafe_{mp}.json"


def write(matches: list[dict] | None = None, out: Path = OUT) -> list[Path]:
    """data/strafe/strafe_<map>.json for every map with traced lost duels."""
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for mp, ss in spots(setups.load_matches() if matches is None else matches).items():
        f = spot_file(mp, out)
        f.write_text(json.dumps(ss, separators=(",", ":")))
        written.append(f)
    (out / f"{CLIENT_CFG}.cfg").write_text(client_cfg())
    return written


def client_cfg() -> str:
    return keys_cfg("counter-strafe", "strafedrill", "strafe", "this rep again")


def maps(candidates: list[str], folder: Path = OUT) -> list[str]:
    """Those of `candidates` that have spots."""
    return [m for m in candidates if spot_file(m, folder).exists()]


def session(mp: str, folder: Path = OUT, laps: int = 0) -> dict:
    """The drill part of the plugin's session.json for map `mp`. `laps`: rounds over the
    spots before the session is complete (0: until the time is up)."""
    return {"laps": laps, "spots": json.loads(spot_file(mp, folder).read_text())}


def score(rs: list[dict], wins: list[tuple[float, float]] | None = None, slack: float = 5.0) -> dict:
    """Moving first shots %, wins, and the median time from his appearing to my first hit."""
    def inside(r: dict) -> bool:
        return wins is None or any(a - slack <= r.get("t", 0) <= b + slack for a, b in wins)
    reps = [r for r in rs if "result" in r and inside(r)]
    ends = [r for r in rs if r.get("event") in ("complete", "timeup")]
    end = ends[-1] if ends else {}
    shot = [r for r in reps if r.get("moving") is not None]
    moving = sum(bool(r["moving"]) for r in shot)
    won = sum(bool(r.get("won")) for r in reps)
    pct = round(100 * moving / len(shot), 1) if shot else None
    judged = [r for r in reps if "stop" in r and (r.get("moving") is not None or r["result"] == "parked")]
    counter = sum(r["stop"] == "counter" and r.get("moving") is False for r in judged)
    release = sum(r["stop"] == "release" and r.get("moving") is False for r in judged)
    rpct = round(100 * release / len(judged), 1) if judged else None
    cpct = counter_gate(round(100 * counter / len(judged), 1) if judged else None, pct, rpct)
    enough = len(shot) >= MIN_REPS or bool(end)
    return {
        "reps": len(reps), "won": won, "won_pct": round(100 * won / len(reps), 1) if reps else None,
        "shots": len(shot), "moving": moving,
        "moving_pct": pct if enough else None,
        "counter": counter, "counter_pct": cpct if enough else None,
        "release": release, "release_pct": rpct if enough else None,
        "stops": dict(Counter(r["stop"] for r in judged if r["stop"])),
        "speed_stops": dict(Counter(r["speed_stop"] for r in judged if r.get("speed_stop"))),
        "parked": sum(r["result"] == "parked" for r in reps),
        "prefires": sum(bool(r.get("prefire")) for r in reps),
        "speed": median([r["speed"] for r in shot if isinstance(r.get("speed"), (int, float))]),
        "react_s": median([r["react_s"] for r in reps if isinstance(r.get("react_s"), (int, float))]),
        "complete": end.get("event") == "complete", "ended": end.get("event"), "ended_t": end.get("t"),
    }


# ---- the headless self-test (coach.serverdrills.SelfTest, tools/peekserver/e2e.py)

def test_stage(tmp: Path, n: int) -> dict:
    """`n` near spots of TEST_MAP with a rifle into tmp/strafe/; four laps, then the session
    completes. Several, as one spot can give no shot: at Long Doors the two bots never fire across
    the doors (a timeout every run), and at the next spot the bot playing me may die before he
    fires (bot e2e 5/9 on 2026-12-15). A second lap gives that spot a second try. Plus the
    nearest long spot (LONG units or more, a rifle first): where its first bullet landed; and
    the nearest close pistol spot: its streak of moving fails broken (in 2 laps the
    long spot went unplayed)."""
    rank = lambda s: (s["me"]["weapon"] not in RIFLES, s["dist"])
    every = sorted(test_spots(spot_file(TEST_MAP), spots), key=rank)
    near = every[:n]
    far = [] if any(s["dist"] >= LONG for s in near) else [s for s in every if s["dist"] >= LONG][:1]
    close = [] if any(map(_close, near)) else sorted(filter(_close, every), key=lambda s: s["dist"])[:1]
    (tmp / "strafe").mkdir(exist_ok=True)
    spot_file(TEST_MAP, tmp / "strafe").write_text(json.dumps(near + far + close))
    return {"folder": tmp / "strafe", "laps": 4}


def test_checks(reps: list[dict]) -> list[tuple[str, bool]]:
    return [("a speed was read at a first shot", any(isinstance(r.get("speed"), (int, float)) for r in reps)),
            ("the first shot was told moving or stopped", any(r.get("moving") is not None for r in reps)),
            ("how he stopped was named", any(r.get("stop") in ("counter", "release", "still", "moving") for r in reps)),
            ("his A/D keys were read: a tap of the other key while moving", any((r.get("taps") or 0) > 0 for r in reps)),
            ("the bot came only while he strafed (above the limit in the last 0.3 s)",
             any(r.get("shown_fast_ms") is not None for r in reps)
             and all(r["shown_fast_ms"] <= 300 for r in reps if r.get("shown_fast_ms") is not None)),
            ("clean wins were told, never from standing still", any("clean" in r for r in reps) and not any(
                r.get("clean") and (r.get("stop") == "still" or (r.get("stop") == "release" and r.get("speed") == 0))
                for r in reps)),
            ("near misses were told: over by at a moving shot, the time from letting go at a release",
             any("over" in r and "up_ms" in r for r in reps) and all(
                 r.get("over") is not None for r in reps if r.get("result") == "moving" and _over(r))
             and all(r.get("up_ms") is not None for r in reps if r.get("stop") == "release")),
            ("away paused the rep, not a row: no input for 3 s, then the scoreboard (the first rep's row tells both)",
             bool(reps) and {"idle", "scoreboard"} <= set(reps[0].get("away") or []) and (reps[0].get("away_s") or 0) > 0),
            ("the first bullet's place was logged at a long spot, and a clean win only with a head first hit",
             any(r.get("long") and r.get("first_hit") for r in reps)
             and all(r.get("first_hit") == "head" for r in reps if r.get("clean"))),
            ("a close pistol streak was broken: 2 moving fails in a row, then a rep held back, the trail logged",
             any((r.get("streak") or 0) >= 2 and r.get("held_s") for r in reps)
             and all(bool(r.get("held_s")) == ((r.get("streak") or 0) >= 2) for r in reps)
             and all(r.get("trail") for r in reps if r.get("result") == "moving" and _close(r))),
            ("damage and the bot's health were logged", any("dmg_dealt" in r and "bot_hp_end" in r for r in reps))]


def _close(r: dict) -> bool:
    """A close pistol spot or row (dist, weapon), as Spot.ClosePistol."""
    return r.get("dist", CLOSE) < CLOSE and str((r.get("me") or r).get("weapon")).removeprefix("weapon_") in PISTOLS


def _over(r: dict) -> bool:
    """Was the row's judged shot above the limit?"""
    return isinstance(r.get("speed"), (int, float)) and r["speed"] > r.get("limit", 0)


def main() -> None:
    for f in write():
        print(f)


if __name__ == "__main__":
    main()
