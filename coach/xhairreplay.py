"""Crosshair drill on our own server: kuhy's lost duels as crosshair-placement spots.

Each lost duel with a demo trace (coach.duels) becomes one spot. Contact is the
killer's first shot in the trace. Kuhy starts LEAD_S before contact where he stood
then, looking where he looked. A bot stands where the killer stood at contact,
looking where he looked, and holds still. The XhairReplay plugin measures how far
kuhy's crosshair is from the bot's head when he first sees the bot (the game's own
spotting). The bot then fights back after the killer's own reaction time, counted from when
his gun can fire (the CZ75's slow draw is not held against him).

Crosshair height is judged at first sight too (no earlier than 0.5 s into the rep, as a rep
starts with the match's view): his crosshair more than HEIGHT_TOL units above or below the
bot's head, at the bot's distance, ends the rep at once as failed (result "height"), kill or
no kill. After each rep the plugin hangs a picture in front of his view, no words: the bot's
head, the height band, his crosshair, an arrow to the head, the match's miss as a ring, and
won or lost (plugins/XhairReplay/Picture.cs).

`match_deg` is the same measure in the match, at contact: the baseline to beat.

Plugin rows in csgo/xhairreplay/results.jsonl:

    {"t", "session", "map", "spot", "label", "result": "won|lost|timeout|height", "won",
     "off_deg": float|null, "height_off": float|null (units, + too high),
     "side_off": float|null (degrees, + left of his head), "match_deg", "hits", "head_hits", "react_s": float|null, "secs"}
    {"t", "session", "map", "event": "complete|timeup", "reps", "spots"}

score() works like the console version of the drill (coach.gamelog.clean_runs):
a run is RUN_LEN reps in a row, and it is clean when every rep was won, every hit was on
the head and the crosshair height was kept. It also gives the median degrees off at first
sight and the share of reps with the height kept.

    python -m coach.xhairreplay          # write data/xhair/xhair_<map>.json
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from coach import setups
from coach.paths import ROOT
from coach.peekreplay import RIFLES, _side, keys_cfg, pretty, reaction

OUT = ROOT / "data" / "xhair"
CLIENT_CFG = "cs2coach_xhair"
TEST_MAP = "de_dust2"   # the self-test's map (tools/peekserver/e2e.py)
LEAD_S = 1.5          # he starts this long before contact
EYE = 64.0            # standing eye height over the feet
HEAD = 64.0           # head height of a standing enemy over his feet
RUN_LEN = 5           # reps per run (the gate: a run of 5+ kills, every hit on the head)
HEIGHT_TOL = 12.0     # units above or below the head his crosshair may sit at first sight
MIN_REPS = 5          # reps with a measure before a median counts (unless the session ended)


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


def spots(matches: list[dict]) -> dict[str, list[dict]]:
    """map -> spots, the worst crosshair placement in the match first."""
    out: dict[str, list[dict]] = {}
    for m in matches:
        mp = m.get("map")
        for d in m.get("lost_duels") or []:
            if mp and (s := spot(d, mp)):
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


def session(mp: str, folder: Path = OUT, run_len: int = RUN_LEN, laps: int = 0,
            height_tol: float = HEIGHT_TOL) -> dict:
    """The drill part of the plugin's session.json for map `mp`. `laps`: rounds over the
    spots before the session is complete (0: until the time is up)."""
    return {"run_len": run_len, "laps": laps, "height_tol": height_tol,
            "spots": json.loads(spot_file(mp, folder).read_text())}


def median(vals: list[float]) -> float | None:
    vals = sorted(vals)
    if not vals:
        return None
    mid = len(vals) // 2
    return vals[mid] if len(vals) % 2 else round((vals[mid - 1] + vals[mid]) / 2, 1)


def height_kept(r: dict) -> bool:
    """His crosshair height within HEIGHT_TOL at first sight (or not judged: older rows, never seen)."""
    h = r.get("height_off")
    return r.get("result") != "height" and (not isinstance(h, (int, float)) or abs(h) <= HEIGHT_TOL)


def clean(r: dict) -> bool:
    """A rep he won with every hit on the head and the crosshair height kept."""
    return bool(r.get("won")) and r.get("hits", 0) > 0 and r.get("head_hits") == r.get("hits") and height_kept(r)


def score(rs: list[dict], wins: list[tuple[float, float]] | None = None, slack: float = 5.0,
          run_len: int = RUN_LEN) -> dict:
    """Clean runs, median degrees off at first sight, and the match baseline for the same reps."""
    def inside(r: dict) -> bool:
        return wins is None or any(a - slack <= r.get("t", 0) <= b + slack for a, b in wins)
    reps = [r for r in rs if "result" in r and inside(r)]
    ends = [r for r in rs if r.get("event") in ("complete", "timeup")]
    end = ends[-1] if ends else {}
    runs = [reps[i:i + run_len] for i in range(0, len(reps) - run_len + 1, run_len)]
    seen = [r for r in reps if isinstance(r.get("off_deg"), (int, float))]
    deg = median([r["off_deg"] for r in seen])
    hits = sum(r.get("hits", 0) for r in reps)
    head = sum(r.get("head_hits", 0) for r in reps)
    won = sum(bool(r.get("won")) for r in reps)
    judged = [r for r in reps if isinstance(r.get("height_off"), (int, float)) or r.get("result") == "height"]
    return {
        "reps": len(reps), "won": won, "won_pct": round(100 * won / len(reps), 1) if reps else None,
        "runs": len(runs), "clean_runs": sum(all(clean(r) for r in run) for run in runs) if reps else None,
        "head_pct": round(100 * head / hits, 1) if hits else None,
        "height_pct": round(100 * sum(map(height_kept, judged)) / len(judged), 1) if judged else None,
        "seen": len(seen), "xhair_deg": deg if len(seen) >= MIN_REPS or end else None,
        "match_deg": median([r["match_deg"] for r in seen if isinstance(r.get("match_deg"), (int, float))]),
        "complete": end.get("event") == "complete", "ended": end.get("event"), "ended_t": end.get("t"),
    }


# ---- the headless self-test (coach.serverdrills.SelfTest, tools/peekserver/e2e.py)

def test_spots(f: Path, spots_of) -> list[dict]:
    """TEST_MAP's spots: the data file `f`, else built from the parsed matches."""
    return json.loads(f.read_text()) if f.exists() else spots_of(setups.load_matches()).get(TEST_MAP, [])


def test_stage(tmp: Path, n: int) -> dict:
    """`n` spots of TEST_MAP into tmp/xhair/, the ones a bot sees at once (he looked near the
    killer in the match), with a rifle; one lap so the session completes."""
    ss = test_spots(spot_file(TEST_MAP), spots)
    ss = sorted(ss, key=lambda s: (s["me"]["weapon"] not in RIFLES, s["match_deg"]))[:n]
    (tmp / "xhair").mkdir(exist_ok=True)
    spot_file(TEST_MAP, tmp / "xhair").write_text(json.dumps(ss))
    return {"folder": tmp / "xhair", "laps": 1}


def test_checks(reps: list[dict]) -> list[tuple[str, bool]]:
    return [("degrees off his head measured at first sight", any(isinstance(r.get("off_deg"), (int, float)) for r in reps)),
            ("a fight followed (hits or a kill)", any(r.get("hits") or r.get("result") == "lost" for r in reps)),
            ("crosshair height measured", any(isinstance(r.get("height_off"), (int, float)) for r in reps))]


def main() -> None:
    for f in write():
        print(f)


if __name__ == "__main__":
    main()
