"""Crosshair drill on our own server: kuhy's lost duels as crosshair-placement spots.

Each lost duel with a demo trace (coach.duels) becomes one spot. Contact is the
killer's first shot in the trace. Kuhy starts LEAD_S before contact where he stood
then, looking where he looked, frozen there until the match's gun is out; the rep's clock
starts only then (plugins/XhairReplay/XhairReplay.Draw.cs). A bot stands where the killer stood at contact,
looking where he looked, and holds still. The XhairReplay plugin measures how far
kuhy's crosshair is from the bot's head when he first sees it: his eye's line of sight to the
head, neck and shoulder, 2 of 3 clear (plugins/XhairReplay/Sight.cs; the radar's spotting only on
a server without traces). The bot then fights back after the killer's own reaction time, counted from when
his gun can fire (the CZ75's slow draw is not held against him).

Crosshair height is judged from first sight on (no earlier than the grace, 0.5 s into the rep,
as a rep starts with the match's view), every tick: his crosshair out of the band for 0.15 s on
end fails the rep (result "height"), kill or no kill; in it once, it is kept. The band is
HEIGHT_TOL units above and below the bot's head or 1 degree at his distance, the wider; an AWP's
or Scout's reaches 24 units further down (a body shot kills). His view more than SIDE_TOL (15)
degrees to the side of the head as long fails it as "angle", on every spot. Spots nearer than
MIN_GROUND or steeper than MAX_STEEP_DEG are left out (fair()). After each rep the plugin hangs a picture in front of his view, no words: the bot's
head, the height band, his crosshair, an arrow to the head, the match's miss as a ring, and
won or lost (plugins/XhairReplay/Picture.cs).

`match_deg` is the same measure in the match, at contact: the baseline to beat.

Plugin rows in csgo/xhairreplay/results.jsonl:

    {"t", "session", "map", "spot", "label", "result": "won|lost|timeout|height", "won",
     "off_deg": float|null, "height_off": float|null (units, + too high),
     "side_off": float|null (degrees, + left of his head), "match_deg", "hits", "head_hits", "react_s": float|null, "secs"}
    {"t", "session", "map", "event": "complete|timeup", "reps", "spots"}

Newer rows add "kind" (angle|height), "grace", "seen_t", "start_visible", "trigger_s", "shots",
"run_len"; results add "angle", "slow" and timeout_unseen|timeout_noshot|timeout_missed.
Since idea 1797519772-0: "sight" (trace|spotted: what said he saw the head) and
"spotted_not_visible" (seconds the radar had the bot seen while his head was out of sight).
Since idea 1797519772-1: "on_deg", how close to the head's middle counts as on his head at his
distance, atan((head radius 4.5 + 3) / distance) within 0.4..2.5 degrees (a flat 2.5 before);
the 0.4 s "slow" clock starts only once his head is visible and the crosshair within on_deg.
Since idea 1797519772-2: a rep seen in its first 0.1 s has kind "flick" and "start_off" (degrees
his view was off the head then); its "grace" is 0.25 s + start_off / 120, never less than the
spot's; score() keeps it out of the spots' last 6 (and, being start_visible, the median).
Since idea 1797519772-3: "draw_s" (seconds from the equip until his gun was out, when the rep's
clock started; 4 s at most), react_s counts from first sight or the gun out, whichever is later,
and a height spot fails "angle" past SIDE_TOL too (before, only an angle spot did).
Since idea 1797519772-4: "first_head" (his first hit on the head), and a kill in over 3 shots or
with its first hit off the head is result "won_spray", "won" false (coach.xhairscore.won).
Since idea 1797519772-5: after test_after_s of training up to test_laps test laps of run_len
different spots drawn evenly, rows "test" (lap), "test_rep", "test_len"; the gate counts clean laps.
Since idea 1797519772-6: "hidden_s", and a dead rep ends early (coach.xhairscore.dead_ok).
Since idea 1797519772-7: "hint", the rep showed the head-height line (coach.xhairhint).
Since 2026-12-18: "tol_lo", "tol_hi" (the band judged by, units under/over the head) and "ground".
score(): coach.xhairscore. session() gives each spot his last 10 results there ("recent", the
plugin draws weak spots more often) and "retired" (5 wins in a row with the height kept today),
and a run_len of 7 once the gate is passed.

    python -m coach.xhairreplay          # write data/xhair/xhair_<map>.json
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from coach import setups, xhairhint
from coach.paths import ROOT
from coach.peekreplay import RIFLES, _side, keys_cfg, pretty, reaction
from coach.xhairscore import (HEIGHT_TOL, MIN_REPS, RUN_LEN, TEST_AFTER_S, TEST_LAPS, clean, dead_ok, drawn_ok,  # noqa: F401
                              flick_ok, height_kept, kills_ok, laps_ok, median, score, won)

OUT = ROOT / "data" / "xhair"
CLIENT_CFG = "cs2coach_xhair"
TEST_MAP = "de_dust2"   # the self-test's map (tools/peekserver/e2e.py)
LEAD_S = 1.5          # he starts this long before contact
EYE = 64.0            # standing eye height over the feet
HEAD = 64.0           # head height of a standing enemy over his feet
RUN_LEN_UP = 7        # reps per run once the gate is passed
RECENT = 10           # results per spot the plugin weighs
RETIRE = 5            # wins in a row (height kept) that retire a spot for the day
MIN_GROUND = 200.0    # a spot nearer than this (units along the ground) is no crosshair-height spot
MAX_STEEP_DEG = 20.0  # nor one whose killer is more than this above or below him


def aim(src: list[float], dst: list[float]) -> tuple[float, float]:
    """(yaw, pitch) that puts the crosshair of a player at `src` (x, y, z feet) on the head
    of a player at `dst`. CS2: yaw counter-clockwise from +x, pitch positive looking down."""
    dx, dy = dst[0] - src[0], dst[1] - src[1]
    dz = (dst[2] + HEAD) - (src[2] + EYE)
    return math.degrees(math.atan2(dy, dx)), -math.degrees(math.atan2(dz, math.hypot(dx, dy)))


def wrap(a: float) -> float:
    """An angle difference in [-180, 180)."""
    return (a + 180.0) % 360.0 - 180.0


def off_deg(me: list[float], enemy: list[float]) -> float:
    """Degrees between his view (me = x, y, z, yaw, pitch) and the enemy's head."""
    yaw, pitch = aim(me, enemy)
    return round(math.hypot(wrap(me[3] - yaw), me[4] - pitch), 1)


def _at(frames: list[dict], t: float) -> dict:
    """The frame nearest to time t."""
    return min(frames, key=lambda f: abs(f["t"] - t))


def spot(d: dict, mp: str) -> dict | None:
    """One lost duel with a trace as the plugin's spot, or None if the trace is too short."""
    tr = d.get("trace") or {}
    frames = tr.get("frames") or []
    if len(frames) < 2:
        return None
    t0, t_end = frames[0]["t"], frames[-1]["t"]
    shots = sorted(t for t in tr.get("killer_shots") or [] if t >= t0)
    contact = shots[0] if shots else t_end
    start = max(t0, contact - LEAD_S)
    me0, hit = _at(frames, start), _at(frames, contact)
    x, y, z, yaw, pitch = me0["me"]
    kx, ky, kz, kyaw, kpitch = hit["killer"]
    me_d, killer_d = d.get("me") or {}, d.get("enemy") or {}
    return {
        "map": mp, "round": d.get("round"),
        "label": f"{pretty(me_d.get('place'))} vs {pretty(killer_d.get('place'))}",
        "me": _side(tr.get("me") or {}, None) | {"pos": [x, y, z], "ang": [pitch, yaw]},
        "killer": _side(tr.get("killer") or {}, d.get("weapon")) | {"pos": [kx, ky, kz], "ang": [kpitch, kyaw]},
        "me_frames": [[f["t"] - start, *f["me"]] for f in frames if start <= f["t"] <= contact],
        "react_s": reaction(frames, contact),
        "match_deg": off_deg(hit["me"], hit["killer"]),
    }


def fair(s: dict) -> bool:
    """A spot that trains crosshair height (kuhy, 2026-12-18: "the examples I train are stupid
    sometimes"): the killer at least MIN_GROUND units away along the ground at contact, where a
    flat band is a few degrees, not most of the screen (Lower Tunnel at 98 u, Bombsite B vs Hole
    at 161 u), and no more than MAX_STEEP_DEG above or below him (Under A vs Under A: 225 u up at
    152 u, 56 degrees, a look straight up, not a placement)."""
    me = s["me_frames"][-1][1:4] if s.get("me_frames") else s["me"]["pos"]
    k = s["killer"]["pos"]
    ground = math.hypot(k[0] - me[0], k[1] - me[1])
    return ground >= MIN_GROUND and math.degrees(math.atan2(abs(k[2] - me[2]), ground)) <= MAX_STEEP_DEG


def spots(matches: list[dict]) -> dict[str, list[dict]]:
    """map -> spots, the worst crosshair placement in the match first."""
    out: dict[str, list[dict]] = {}
    for m in matches:
        mp = m.get("map")
        for d in m.get("lost_duels") or []:
            if mp and (s := spot(d, mp)) and fair(s):
                out.setdefault(mp, []).append(s)
    return {mp: sorted(ss, key=lambda s: -s["match_deg"]) for mp, ss in out.items()}


def spot_file(mp: str, folder: Path = OUT) -> Path:
    return folder / f"xhair_{mp}.json"


def write(matches: list[dict] | None = None, out: Path = OUT) -> list[Path]:
    """data/xhair/xhair_<map>.json for every map with traced lost duels."""
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for mp, ss in spots(setups.load_matches() if matches is None else matches).items():
        f = spot_file(mp, out)
        f.write_text(json.dumps(ss, separators=(",", ":")))
        written.append(f)
    (out / f"{CLIENT_CFG}.cfg").write_text(client_cfg())
    return written


def client_cfg() -> str:
    return keys_cfg("crosshair", "xhairreplay", "xhair", "this rep again")


def maps(candidates: list[str], folder: Path = OUT) -> list[str]:
    """Those of `candidates` that have spots."""
    return [m for m in candidates if spot_file(m, folder).exists()]


def level_run_len() -> int:
    """RUN_LEN_UP once the xhair gate is passed (3 sessions in a row), else RUN_LEN."""
    from coach import today
    from coach.gui_data import load_tracker, plan
    d = next((d for d in plan()["drills"] if d["id"] == "xhair"), None)
    return RUN_LEN_UP if d and today.gate_passed(d, load_tracker()["sessions"], 3) else RUN_LEN


def past(mp: str) -> list[dict]:
    """His earlier xhair reps on `mp`, oldest first (coach.history)."""
    from coach import history
    return [r | {"_date": h.get("date")} for h in history.load() if h.get("drill") == "xhair"
            for r in h.get("rows") or [] if r.get("map") == mp and "result" in r]


def weigh(ss: list[dict], rows: list[dict], day: str) -> list[dict]:
    """Each spot with his last RECENT results there and whether it is retired today."""
    out = []
    for s in ss:
        mine = [r for r in rows if r.get("label") == s["label"] and r.get("match_deg") == s["match_deg"]]
        last = [r for r in mine if r.get("_date") == day][-RETIRE:]
        out.append(s | {"recent": [won(r) for r in mine][-RECENT:],
                        "retired": len(last) == RETIRE and all(won(r) and height_kept(r) for r in last)})
    return out


def session(mp: str, folder: Path = OUT, run_len: int | None = None, laps: int = 0,
            height_tol: float = HEIGHT_TOL, start_spot: int = 0, rows: list[dict] | None = None,
            day: str | None = None, test_after_s: float = TEST_AFTER_S) -> dict:
    """The drill part of the plugin's session.json for map `mp`. `laps`: rounds over the
    spots before the session is complete (0: until the time is up). `start_spot`: the first
    spot (1-based), a session resumed after a crash. `rows`: his earlier reps (default: history)."""
    from datetime import date
    ss = [s for s in json.loads(spot_file(mp, folder).read_text()) if fair(s)]  # a file written before fair()
    return {"run_len": run_len or level_run_len(), "laps": laps, "height_tol": height_tol,
            "start_spot": start_spot, "test_after_s": test_after_s, "test_laps": TEST_LAPS,
            "spots": weigh(ss, past(mp) if rows is None else rows, day or date.today().isoformat())}


# ---- the headless self-test (coach.serverdrills.SelfTest, tools/peekserver/e2e.py)

def test_spots(f: Path, spots_of) -> list[dict]:
    """TEST_MAP's spots: the data file `f`, else built from the parsed matches."""
    return json.loads(f.read_text()) if f.exists() else spots_of(setups.load_matches()).get(TEST_MAP, [])


def test_stage(tmp: Path, n: int) -> dict:
    """`n` spots of TEST_MAP into tmp/xhair/, the ones a bot sees at once (he looked near the
    killer in the match), with a rifle; one lap so the session completes. Played first
    (start_spot 1): a rifle spot turned TURN degrees away from the head (turned()), a flick rep
    whose start offset earns a grace over the spot's 0.5 s. Its test lap starts at once (test_after_s 0)
    after that first rep: every spot once."""
    all_ss = [s for s in test_spots(spot_file(TEST_MAP), spots) if fair(s)]  # session() leaves the others out
    ss = sorted(all_ss, key=lambda s: (s["me"]["weapon"] not in RIFLES, s["match_deg"]))[:n]
    first = turned(all_ss)
    (tmp / "xhair").mkdir(exist_ok=True)
    spot_file(TEST_MAP, tmp / "xhair").write_text(json.dumps([first, *ss] if first else ss))
    return {"folder": tmp / "xhair", "laps": 1, "run_len": RUN_LEN, "rows": xhairhint.stage_rows(first),
            "start_spot": 1 if first else 0, "test_after_s": 0}


TURN = 60.0   # degrees the self-test's flick spot starts turned away from the head


def start_off(s: dict) -> float:
    """Degrees his start view is off the killer's head (me "ang" is [pitch, yaw])."""
    pitch, yaw = s["me"]["ang"]
    return off_deg([*s["me"]["pos"], yaw, pitch], s["killer"]["pos"])


def turned(ss: list[dict]) -> dict | None:
    """A copy of the rifle spot whose start view is nearest its killer's head (seen at once),
    its start view and path turned TURN degrees to the side, "turned" in its label; None
    without a rifle spot."""
    rifles = [s for s in ss if s["me"]["weapon"] in RIFLES]
    if not rifles:
        return None
    s = min(rifles, key=start_off)
    pitch, yaw = s["me"]["ang"]
    return s | {"label": f"{s['label']} (turned)", "me": s["me"] | {"ang": [pitch, wrap(yaw + TURN)]},
                "me_frames": [[*f[:4], wrap(f[4] + TURN), *f[5:]] for f in s["me_frames"]]}


def test_checks(reps: list[dict]) -> list[tuple[str, bool]]:
    return [("degrees off his head measured at first sight", any(isinstance(r.get("off_deg"), (int, float)) for r in reps)),
            ("a fight followed (hits or a kill)", any(r.get("hits") or r.get("result") == "lost" for r in reps)),
            ("crosshair height measured", any(isinstance(r.get("height_off"), (int, float)) for r in reps)),
            ("grace and first-sight time logged", any("grace" in r and "seen_t" in r for r in reps)),
            ("first sight from line-of-sight traces, not the radar", any(r.get("sight") == "trace" for r in reps)),
            ("on his head scaled with his distance (0.4 to 2.5 degrees)",
             any(isinstance(d := r.get("on_deg"), (int, float)) and 0.4 <= d <= 2.5 for r in reps)),
            ("a rep seen in its first 0.1 s is a flick, with its own grace", any("kind" in r for r in reps)
             and all(flick_ok(r) for r in reps if "kind" in r)),
            ("the clock started with his gun out (draw_s logged, under the 4 s cap)", drawn_ok(reps)),
            ("a flick from over 30 degrees off gets the longer grace (the turned spot)",
             any(r.get("kind") == "flick" and (r.get("start_off") or 0) > 30 and r.get("grace", 0) > 0.5 for r in reps)),
            ("shots and first hit logged; a kill is won only in 3 shots or fewer, the first hit on his head", kills_ok(reps)),
            ("a test lap: different spots drawn evenly, numbered, played whole (at most 3)", laps_ok(reps)),
            ("his head out of sight 1 s after a shot (2 s with none) ends the rep", dead_ok(reps)), *xhairhint.checks(reps)]


def main() -> None:
    for f in write():
        print(f)


if __name__ == "__main__":
    main()
