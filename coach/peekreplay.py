"""Replayed peek drill: lost duels for the PeekReplay plugin, and its results scored.

coach.setups turns lost duels into console cfgs (the bot frozen on the killer's
spot). This module feeds the dedicated server instead (tools/peekserver/,
plugins/PeekReplay): per map, the spots with a demo trace (coach.duels), most
deaths first, as data/peeks/replay_<map>.json. Each spot carries where I stood
4 s before I died, my gun/health/armor, the killer's gun/health/armor and his
path at 16 Hz, when he opened fire and how fast he reacted.

A drill session copies one map's spots into the server's
csgo/peekreplay/session.json (with a session id, wins needed per spot, minutes).
The plugin appends one JSON line per rep to csgo/peekreplay/results.jsonl:

    {"t", "session", "map", "spot", "label", "result": "won|lost|timeout", "won",
     "head_first": true|false|null, "my_hits", "engage", "secs", ...}
    {"t", "session", "map", "event": "complete|timeup", "cleared", "spots"}

score() reads those lines back: duel win %, head-first % (the drill gate, like the
console version: of the reps where I hit him, the first hit was on the head). It
scores after MIN_REPS hits, or once the plugin ended the session (all spots
cleared or time up), so a session always gets a number when it ends.

    python -m coach.peekreplay          # write data/peeks/replay_<map>.json
"""
from __future__ import annotations

import json
import math
import os
import re
from pathlib import Path

from coach import setups
from coach.paths import ROOT

OUT = ROOT / "data" / "peeks"
CLIENT_CFG = "cs2coach_peekreplay"
WINS_NEEDED = 2
MIN_REPS = 10                  # reps with a hit needed for a head-first score (as gamelog.PEEK_MIN_COUNT)
FLICK_DEG = 20.0              # his view this far off me: not on me yet (the flick starts after)
REACT_DEFAULT, REACT_MIN, REACT_MAX = 0.3, 0.15, 0.6
FALLBACK_GUN = "weapon_ak47"

# Display names (demoparser's active_weapon_name) -> CS2 classnames.
WEAPONS = {
    "AK-47": "ak47", "M4A4": "m4a1", "M4A1-S": "m4a1_silencer", "AWP": "awp", "SSG 08": "ssg08",
    "SG 553": "sg556", "AUG": "aug", "FAMAS": "famas", "Galil AR": "galilar", "G3SG1": "g3sg1",
    "SCAR-20": "scar20", "MP9": "mp9", "MAC-10": "mac10", "MP7": "mp7", "MP5-SD": "mp5sd",
    "UMP-45": "ump45", "P90": "p90", "PP-Bizon": "bizon", "Nova": "nova", "XM1014": "xm1014",
    "MAG-7": "mag7", "Sawed-Off": "sawedoff", "M249": "m249", "Negev": "negev",
    "Glock-18": "glock", "USP-S": "usp_silencer", "P2000": "hkp2000", "P250": "p250",
    "Five-SeveN": "fiveseven", "Tec-9": "tec9", "CZ75-Auto": "cz75a", "Desert Eagle": "deagle",
    "R8 Revolver": "revolver", "Dual Berettas": "elite", "Zeus x27": "taser",
}
_BY_KEY = {re.sub(r"[^a-z0-9]", "", k.lower()): v for k, v in WEAPONS.items()}
_CLASSES = set(WEAPONS.values())


def classname(name: str | None) -> str | None:
    """'AK-47' / 'ak47' / 'weapon_ak47' -> 'weapon_ak47'; None for knives, nades and unknowns."""
    if not name:
        return None
    n = name.strip()
    if n.lower().startswith("weapon_"):
        n = n[7:]
    if n.lower() in _CLASSES:
        return "weapon_" + n.lower()
    hit = _BY_KEY.get(re.sub(r"[^a-z0-9]", "", n.lower()))
    return "weapon_" + hit if hit else None


def pretty(place: str | None) -> str:
    """'UpperTunnel' -> 'Upper Tunnel'; None -> '?'."""
    return re.sub(r"(?<=[a-z])(?=[A-Z])|(?<=[A-Za-z])(?=\d)", " ", place) if place else "?"


def _off(f: dict) -> float | None:
    """Degrees between his view (yaw) and the line to me."""
    kx, ky, _, kyaw, _ = f["killer"]
    mx, my = f["me"][0], f["me"][1]
    if math.hypot(mx - kx, my - ky) < 1:
        return None
    want = math.degrees(math.atan2(my - ky, mx - kx))
    return abs((want - kyaw + 180) % 360 - 180)


def reaction(frames: list[dict], first_shot: float) -> float:
    """His reaction from the recording: the flick, from the last frame his view was more than
    FLICK_DEG off me up to his first shot. Already on me all along (he held the angle):
    REACT_MIN. A view cone alone says nothing (it ignores walls). Clamped."""
    before = [f for f in frames if f["t"] <= first_shot + 1e-6]
    if not before:
        return REACT_DEFAULT
    for f in reversed(before):
        off = _off(f)
        if off is not None and off > FLICK_DEG:
            return round(min(REACT_MAX, max(REACT_MIN, first_shot - f["t"])), 3)
    return REACT_MIN


def _side(lo: dict, fallback: str | None) -> dict:
    return {"weapon": classname(lo.get("weapon")) or classname(fallback) or FALLBACK_GUN,
            "health": int(lo.get("health") or 100), "armor": int(lo.get("armor") or 0),
            "helmet": bool(lo.get("helmet"))}


def replay_spot(s: dict) -> dict | None:
    """A coach.setups spot (its newest duel has a trace) as the plugin's spot."""
    d = s["duel"]
    tr = d.get("trace") or {}
    frames = tr.get("frames") or []
    if len(frames) < 2:
        return None
    first = frames[0]
    t0, t_end = frames[0]["t"], frames[-1]["t"]
    shots = sorted(t for t in tr.get("killer_shots") or [] if t >= t0)
    first_shot = shots[0] if shots else t_end
    me = _side(tr.get("me") or {}, None)
    x, y, z, yaw, pitch = first["me"]
    me |= {"pos": [x, y, z], "ang": [pitch, yaw]}
    return {
        "label": f"{pretty(s['mine'])} vs {pretty(s['theirs'])}", "count": s["count"],
        "me": me, "killer": _side(tr.get("killer") or {}, d.get("weapon")),
        "frames": [[f["t"], *f["killer"]] for f in frames],
        "me_frames": [[f["t"], *f["me"]] for f in frames],  # my path: the self-test's bot walks it
        "engage_t": first_shot, "react_s": reaction(frames, first_shot),
    }


def spots(matches: list[dict]) -> dict[str, list[dict]]:
    """map -> replay spots, most deaths first; only duels with a trace."""
    traced = [m | {"lost_duels": [d for d in m.get("lost_duels") or [] if (d.get("trace") or {}).get("frames")]}
              for m in matches]
    out: dict[str, list[dict]] = {}
    for mp, ss in setups.spots(traced).items():
        rs = [r for r in (replay_spot(s) for s in ss) if r]
        if rs:
            out[mp] = rs
    return out


def replay_file(mp: str, folder: Path = OUT) -> Path:
    return folder / f"replay_{mp}.json"


def write(matches: list[dict] | None = None, out: Path = OUT) -> list[Path]:
    """data/peeks/replay_<map>.json for every map with traced duels, and the client binds cfg."""
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for mp, rs in spots(setups.load_matches() if matches is None else matches).items():
        f = replay_file(mp, out)
        f.write_text(json.dumps(rs, separators=(",", ":")))
        written.append(f)
    (out / f"{CLIENT_CFG}.cfg").write_text(client_cfg())
    return written


def replay_maps(maps: list[str], folder: Path = OUT) -> list[str]:
    """Those of `maps` that have replay spots."""
    return [m for m in maps if replay_file(m, folder).exists()]


def client_cfg() -> str:
    """Run by the game client before it connects: F6 / F7 talk to the plugin."""
    return ("// cs2-coach: keys for the replayed peek drill (generated by coach.peekreplay)\n"
            'bind "F6" "css_peek_again"\n'
            'bind "F7" "css_peek_next"\n'
            'echo "[cs2-coach] replayed peeks: F6 = this duel again, F7 = next spot"\n')


# ---- the server side

def server_home() -> Path:
    base = os.environ.get("CS2COACH_SERVER_HOME") or os.path.join(
        os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "cs2-coach")
    return Path(base)


def server_dir() -> Path:
    return server_home() / "cs2-server" / "game" / "csgo" / "peekreplay"


def write_session(mp: str, sid: str, minutes: float, wins_needed: int = WINS_NEEDED,
                  folder: Path = OUT, dest: Path | None = None, test: bool = False) -> Path:
    """The plugin's session.json for map `mp` (from data/peeks/replay_<map>.json). `test`:
    the headless self-test (tools/peekserver/e2e.py), a bot plays me."""
    dest = dest or server_dir()
    dest.mkdir(parents=True, exist_ok=True)
    body = {"id": sid, "map": mp, "wins_needed": wins_needed, "minutes": minutes,
            "spots": json.loads(replay_file(mp, folder).read_text())} | ({"test": True} if test else {})
    f = dest / "session.json"
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(body, separators=(",", ":")))
    tmp.replace(f)
    (dest / "ready.json").unlink(missing_ok=True)
    return f


def ready(sid: str, folder: Path | None = None) -> bool:
    """The plugin has the map up with session `sid` (it writes ready.json)."""
    try:
        return json.loads(((folder or server_dir()) / "ready.json").read_text()).get("session") == sid
    except (OSError, json.JSONDecodeError):
        return False


def rows(sid: str, folder: Path | None = None) -> list[dict]:
    """The plugin's result lines of session `sid`."""
    try:
        text = ((folder or server_dir()) / "results.jsonl").read_text()
    except OSError:
        return []
    out = []
    for ln in text.splitlines():
        try:
            r = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if isinstance(r, dict) and r.get("session") == sid:
            out.append(r)
    return out


def score(rs: list[dict], wins: list[tuple[float, float]] | None = None, slack: float = 5.0) -> dict:
    """Duel win % and head-first % of the reps (inside the drill windows, if given)."""
    def inside(r: dict) -> bool:
        return wins is None or any(a - slack <= r.get("t", 0) <= b + slack for a, b in wins)
    reps = [r for r in rs if "result" in r and inside(r)]
    ends = [r for r in rs if r.get("event") in ("complete", "timeup")]
    won = sum(bool(r.get("won")) for r in reps)
    hit = [r for r in reps if r.get("head_first") is not None]
    head = sum(bool(r["head_first"]) for r in hit)
    end = ends[-1] if ends else {}
    complete = end.get("event") == "complete"
    # Enough hits, or the plugin ended the session (cleared or time up): score what there is.
    # Reps but never a hit on him: no first hit on the head, 0 %.
    hf = round(100 * head / len(hit), 1) if hit else 0.0 if reps else None
    return {
        "reps": len(reps), "won": won, "won_pct": round(100 * won / len(reps), 1) if reps else None,
        "peeks": len(hit), "head_first": head,
        "head_first_pct": hf if len(hit) >= MIN_REPS or end else None,
        "cleared": end.get("cleared"), "spots": end.get("spots"), "complete": complete,
        "ended": end.get("event"), "ended_t": end.get("t"),
    }


def evidence(ev: dict, sid: str, wins: list[tuple[float, float]], metric: str) -> None:
    """coach.practice evidence for a server session, in place: score, lines, detail. All spots
    cleared in game meets the drill's own requirement, whatever the minutes."""
    rs = rows(sid)
    g = score(rs, wins)
    ev["score"], ev["log_lines"], ev["log"] = g.get(metric), len(rs), g
    ev["ask_score"] = not rs
    if g["complete"]:
        ev["ok_time"] = True
        ev["verified"] = ev["seen_map"] and ev["ok_shots"]


def main() -> None:
    for f in write():
        print(f)


if __name__ == "__main__":
    main()
