"""Spray drill on our own server, at kuhy's own duel distances, with his own guns.

Each lost duel with a demo trace gives a spot: where he stood when the killer opened
fire, facing where the killer stood, so the bot is as far away as the real fight was
(MIN_DIST at least: up close every bullet hits; kuhy). His gun from that duel, if it
sprays (rifles, SMGs, machine guns); else the rifle he used most. The SprayDrill plugin
keeps the bot still and alive; from closer than 80 % of the spot's distance his gun does not fire. A rep is a whole magazine in one hold
(he reloads himself). The plugin learns each gun's pattern from his bullets and draws the
path his crosshair has to trace, shows his spray against it with the fix per ten bullets,
and runs in slow motion: each gun starts at time scale 0.3 and goes up 0.1 per perfect
spray (every bullet within the angle 10 u spans at the spot's distance, from his eye: 1.36 deg
at 421 u; idea 1797521996-4) until full speed (kuhy's ladder).

Plugin rows in csgo/spraydrill/results.jsonl:

    {"t", "session", "map", "spot", "label", "dist", "weapon", "result": "spray|released|partial|moved|blocked",
     "bullets", "mag", "hits", "tens", "miss", "guide", "speed", "sight", "nudge", "short", "line", "held_off",
     "hits_first10", "hits_of_10", "perfect", "within", "cone" (deg; these five spray only), "tally"}
    {"t", "session", "map", "event": "complete|timeup", "sprays", "spots"}
    {"t", "session", "map", "event": "blocked", "spot", "label", "dist", "weapon"}
    {"t", "session", "map", "event": "carried", "from", "sprays", "spot", "reps"}

Line of sight (idea 1797521996-0, plugins/SprayDrill/Sight.cs): at each spot's start a trace from
his eye to the bot's chest; "sight" says what it found: clear, door (a door in the way removed),
nudged (his spot moved "nudge" u sideways, never closer, to see the chest), blocked (no sight;
the spot is skipped with an "event": "blocked" row, unless every spot is), untraced (no trace on
the server). A spray most of whose bullets flew at the chest but stopped 32 u or more short of
it ("short" of them) is "blocked": something was in between, not a 0-hit spray.

Too close (idea 1797521996-1, plugins/SprayDrill/SprayDrill.Close.cs): "moved" reps are stopped
before they are fired. The "line" (u, eye to chest) is 80 % of the spot's distance (300 u at
least, 16 u ahead of his eye on the spot at most), a red arc on the floor around the bot. Past
it his gun does not fire and the HUD says "TOO CLOSE: back up behind the red line"; a hold started there
stays held off until he lets go. "held_off": such holds since the last row. Crossing it
mid-spray ends the spray as "moved".

score() gives hits_first10, the gate's metric (idea 1797521996-2: "8/10 bullets" is what a duel
needs, 7/10 on the first 10 bullets scored 3 on a whole FAMAS magazine): the median, over
whole-magazine sprays, of his hits among the first 10 bullets ("tens"[0] on rows from before
it), once SPRAY_MIN_COUNT are in. hits_of_10, the whole magazine's hits scaled to 10, stays as
the control; also released sprays, perfect ones, holds held off from too close and his speed.

Sprays, not clicks (idea 1797521996-3): "sprays" (whole-magazine sprays; moved, released and
blocked ones don't count) are the session's shots against min_shots ("shots_of": "sprays"), 20
in drills.json: at speed 0.3 a spray and its result take ~20 s, so 30 filled all 10 minutes.
The session's "need" is that number, for the HUD's "sprays 3/20".

A dropped session's sprays are kept (idea 1797521996-5: dropped at 157 s and 77 s, their sprays
thrown away): carry() takes the whole sprays of today's spray sessions on the map that ended
unverified (dropped, partial, crashed), back to the last verified one, into the next session's
"carry" (history.resume): the plugin goes on from their tally and spot, says "last time: 1
scored spray, finish 19 more", and writes them back in an "event": "carried" row, which score()
counts in, so the sessions add up to min_shots. Each spray row's "tally": sprays so far, carried in.

    python -m coach.spraydrill          # write data/spray/spray_<map>.json
"""
from __future__ import annotations

import json
import statistics
from collections import Counter
from pathlib import Path

from coach import drillplan, setups, spraybig, strafedrill
from coach.gamelog import SPRAY_MIN_BULLETS, SPRAY_MIN_COUNT
from coach.keyscfg import keys_cfg
from coach.paths import ROOT
from coach.xhairreplay import TEST_MAP, test_spots

OUT = ROOT / "data" / "spray"
DRILLS = ROOT / "drills" / "drills.json"
CLIENT_CFG = "cs2coach_spray"
TEST_SHOW = ("spot", "label", "result", "bullets", "hits", "hits_first10", "hits_of_10", "sight", "short", "line", "held_off", "within", "cone", "tally", "hud_lines", "hud_said", "event")  # e2e
SPRAYS_PER_SPOT = 3
MIN_DIST = 300.0  # units: closer, the bot fills the screen and every bullet hits
FALLBACK = "weapon_ak47"
SIGHTED = ("clear", "door", "nudged")  # a spot's "sight" with his eye on the bot's chest
SPRAY_GUNS = {
    "ak47", "m4a1", "m4a1_silencer", "galilar", "famas", "sg556", "aug", "mp9", "mac10", "mp7",
    "mp5sd", "ump45", "p90", "bizon", "m249", "negev",
}


def sprays(weapon: str) -> bool:
    return weapon.removeprefix("weapon_") in SPRAY_GUNS


def spots(matches: list[dict]) -> dict[str, list[dict]]:
    """map -> spots (strafedrill geometry: at contact, facing him), nearest first; a gun that
    does not spray becomes the spray gun he used most in these duels."""
    out: dict[str, list[dict]] = {}
    for mp, ss in strafedrill.spots(matches).items():
        guns = Counter(s["me"]["weapon"] for s in ss if sprays(s["me"]["weapon"]))
        main = guns.most_common(1)[0][0] if guns else FALLBACK
        out[mp] = [{k: s[k] for k in ("map", "round", "label", "me", "killer", "dist")}
                   | {"weapon": s["me"]["weapon"] if sprays(s["me"]["weapon"]) else main}
                   for s in ss if s["dist"] >= MIN_DIST]
    return out


def spot_file(mp: str, folder: Path = OUT) -> Path:
    return folder / f"spray_{mp}.json"


def write(matches: list[dict] | None = None, out: Path = OUT) -> list[Path]:
    """data/spray/spray_<map>.json for every map with traced lost duels."""
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for mp, ss in spots(setups.load_matches() if matches is None else matches).items():
        f = spot_file(mp, out)
        f.write_text(json.dumps(ss, separators=(",", ":")))
        written.append(f)
    (out / f"{CLIENT_CFG}.cfg").write_text(client_cfg())
    return written


def client_cfg() -> str:
    return keys_cfg("spray", "spraydrill", "spray", "back on the spot")


def maps(candidates: list[str], folder: Path = OUT) -> list[str]:
    """Those of `candidates` that have spots."""
    return [m for m in candidates if spot_file(m, folder).exists()]


def need(drills: Path = DRILLS) -> int:
    """The sprays a session needs to verify (drills.json min_shots), for the HUD's "sprays 3/20"."""
    return next((d.get("min_shots", 0) for d in drillplan.read(drills)["drills"] if d["id"] == "spray"), 0)


def session(mp: str, folder: Path = OUT, laps: int = 0, per_spot: int = SPRAYS_PER_SPOT, carry: dict | None = None) -> dict:
    """The drill part of the plugin's session.json for map `mp`; `carry`: carry()'s."""
    return {"laps": laps, "per_spot": per_spot, "need": need(), "spots": json.loads(spot_file(mp, folder).read_text())} \
        | ({"carry": carry} if carry else {})


def whole(r: dict) -> bool:
    """A scored whole-magazine spray."""
    return "hits_of_10" in r and r.get("result", "spray") == "spray" and r.get("bullets", 0) >= SPRAY_MIN_BULLETS


CARRY_KEYS = ("t", "session", "spot", "weapon", "result", "bullets", "hits_first10", "hits_of_10", "perfect", "speed")


def carry(sessions: list[dict], mp: str | None, day: str) -> dict:
    """Session opts for the next spray session on `mp` on `day` (history lines, oldest first): the
    whole sprays of the last sessions that day that ended unverified on `mp`, its spot (1-based)
    and the sprays already done there ("here"); {} if none."""
    chain: list[dict] = []
    for r in reversed([r for r in sessions if r.get("drill") == "spray" and r.get("date") == day]):
        if r.get("why") == "logged" or (r.get("evidence") or {}).get("verified") or r.get("map") != mp:
            break
        chain.insert(0, r)
    rows = [x for r in chain for x in r.get("rows") or [] if isinstance(x, dict) and "result" in x]
    reps = [{k: x[k] for k in CARRY_KEYS if k in x} | {"hits_first10": first10(x)} for x in rows if whole(x)]
    if not reps:
        return {}
    at = [x for x in rows if isinstance(x.get("spot"), int)]
    spot = at[-1]["spot"] if at else 1
    here = 0
    for x in reversed(at):
        if x["spot"] != spot:
            break
        here += x["result"] == "spray"
    return {"carry": {"from": [str(r["server"]) for r in chain if r.get("server")], "spot": spot, "here": here, "reps": reps}}


def first10(r: dict) -> int:
    """His hits among a spray's first 10 bullets ("tens"[0] on rows from before hits_first10)."""
    return r.get("hits_first10", (r.get("tens") or [r["hits_of_10"]])[0])


def score(rs: list[dict], wins: list[tuple[float, float]] | None = None, slack: float = 5.0) -> dict:
    """Median hits of the first 10 bullets over the whole-magazine sprays (and per gun); the
    whole magazine's hits of 10 as the control."""
    def inside(r: dict) -> bool:
        return wins is None or any(a - slack <= r.get("t", 0) <= b + slack for a, b in wins)
    mine = [r for r in rs if inside(r)]
    carried = next((r["reps"] for r in reversed(rs) if r.get("event") == "carried" and isinstance(r.get("reps"), list)), [])
    reps = [r for r in carried if whole(r)] + [r for r in mine if whole(r)]  # today's dropped sessions' first
    ends = [r for r in rs if r.get("event") in ("complete", "timeup")]
    end = ends[-1] if ends else {}
    per = [first10(r) for r in reps]
    mag = [r["hits_of_10"] for r in reps]
    by_gun: dict[str, list[int]] = {}
    for r, f in zip(reps, per):
        by_gun.setdefault(r.get("weapon") or "?", []).append(f)
    enough = bool(per) and (len(per) >= SPRAY_MIN_COUNT or bool(end))
    return {
        "sprays": len(per), "shots_of": "sprays", "carried": len(per) - sum(map(whole, mine)),  # the shots (serverdrills.evidence)
        "hits_first10": statistics.median(per) if enough else None,
        "hits_of_10": statistics.median(mag) if enough else None,
        "per_gun": {g: statistics.median(v) for g, v in by_gun.items()}, "per_spray": per[-20:], "per_spray_mag": mag[-20:],
        "released": sum(r.get("result") == "released" for r in mine),
        "blocked": sum(r.get("result") == "blocked" for r in mine), "held_off": sum(r.get("held_off", 0) for r in mine),
        "perfect": sum(bool(r.get("perfect")) for r in reps),
        "speed": {r["weapon"]: r["speed"] for r in reps if "speed" in r and "weapon" in r},
        "complete": end.get("event") == "complete", "ended": end.get("event"), "ended_t": end.get("t"),
    }


# ---- the headless self-test (coach.serverdrills.SelfTest, tools/peekserver/e2e.py)

def test_stage(tmp: Path, n: int) -> dict:
    """The `n` nearest spots of TEST_MAP (a bot sprays close up) into tmp/spray/; two sprays a
    spot, one lap, so the session completes, and the e2e's hot reload lands between a spot's
    sprays (the tally changes with each; with one, the only change also ended the session)."""
    ss = sorted(test_spots(spot_file(TEST_MAP), spots), key=lambda s: s["dist"])[:n]
    (tmp / "spray").mkdir(exist_ok=True)
    spot_file(TEST_MAP, tmp / "spray").write_text(json.dumps(ss))
    return {"folder": tmp / "spray", "laps": 1, "per_spot": 2, "carry": TEST_CARRY}


TEST_CARRY = {"from": ["test"], "spot": 1, "here": 0, "reps": [  # a dropped session's spray: the tally goes on from it
    {"t": 0.0, "spot": 1, "weapon": "weapon_ak47", "result": "spray", "bullets": 30, "hits_first10": 4, "hits_of_10": 3}]}


def test_checks(reps: list[dict]) -> list[tuple[str, bool]]:
    full = [r for r in reps if r.get("result") == "spray"]
    return [("a whole magazine in one hold was counted, bullet by bullet", bool(full)),
            ("its hits on the head or torso were counted", any(r.get("hits", 0) > 0 for r in full)),
            ("its first 10 bullets were scored for the gate", any(0 <= r.get("hits_first10", -1) <= 10 for r in full)),
            ("its spot's line of sight to the bot was traced and found", any(r.get("sight") in SIGHTED for r in full)),
            # the first rep starts past the line: held off, its hold fired nothing (else a "moved" row would carry it)
            ("a hold from too close was held off before its first bullet",
             any(r.get("held_off", 0) > 0 and r.get("result") != "moved" for r in reps)),
            ("its bullets were judged in degrees from his eye (cone, within), other reps not",
             any(0 < r.get("cone", 0) < 45 and 0 <= r.get("within", -1) <= r.get("bullets", 0) for r in full)
             and not any("within" in r or "perfect" in r for r in reps if r.get("result") != "spray")),
            ("a dropped session's spray was carried in: the tally went on from it",
             bool(full) and [r.get("tally") for r in full] == list(range(2, len(full) + 2))),
            *spraybig.checks(reps)]


def main() -> None:
    for f in write():
        print(f)


if __name__ == "__main__":
    main()
