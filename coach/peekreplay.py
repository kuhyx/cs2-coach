"""Replayed peek drill: lost duels for the PeekReplay plugin, and its results scored.

coach.setups turns lost duels into console cfgs (the bot frozen on the killer's
spot). This module feeds the dedicated server instead (tools/peekserver/,
plugins/PeekReplay): per map, the spots with a demo trace (coach.duels), most
deaths first, as data/peeks/replay_<map>.json. Each spot carries where I stood
4 s before I died, my gun/health/armor, the killer's gun/health/armor and his
path at 16 Hz, when he opened fire and how fast he reacted.

A drill session copies one map's spots into the server's
csgo/peekreplay/session.json (coach.serverdrills writes it: session id, minutes, and
from session() here the wins needed per spot and the spots).
The plugin appends one JSON line per rep to csgo/peekreplay/results.jsonl:

    {"t", "session", "map", "spot", "label", "result": "won|lost|timeout_<why>", "won",
     "head_first": true|false|null, "counted", "my_hits", "shots", "engage", "secs",
     "away": ["idle"|"scoreboard", ...]|null, "away_s", "hp", "armor", ...}
"hp" and "armor" are what he started the rep with, read a tick after the plugin set them: 1 HP, no
armor (Game.Fragile), [1797519465-3] (review 1797519465 saw 100 HP and armor on his HUD: that session
still ran the plugin from before Game.Fragile).

A timeout tells why (plugins/PeekReplay/PeekReplay.Away.cs): timeout_unseen (neither ever
spotted the other), timeout_noshot (no shot from me), timeout_missed (shots, no hit),
timeout_hit (hits, no kill), timeout_afk (no key, turn or shot in its last 6 s, or the
scoreboard held: a menu or AFK; no try of the spot, the same spot again). Before a rep, no
input for 3 s or the scoreboard held makes it wait for a movement key or a shot; its row's
"away" and "away_s" tell those pauses.
    {"t", "session", "map", "event": "complete|timeup", "cleared", "spots"}

Only a win with the first hit on the head, or a first hit that killed ("one_shot": an AWP body
shot; kuhy, 2026-12-18: "I have awp so DEMANDING from me that I hit the HEAD with it to pass is
stupid"), goes toward clearing a spot ("counted"), [1797519465-2] (review 1797519465: Connector vs
CTSpawn was cleared with 2 body-first wins); the HUD tells a body-first one "WON, body first: not
counted".

score() reads those lines back: duel win %, head-first % (the drill gate: of all
reps, won, lost or timed out, the first hit was on the head; a duel he never took
counts against it, [1797519465-0]). Reps whose result is in AWAY (a timeout from
a menu or AFK) are left out of every count, as "away". hit_head_pct keeps the old number, of
the reps where I hit him only (as the console version). It scores after MIN_REPS
reps, or once the plugin ended the session (all spots cleared or time up), so a
session always gets a number when it ends.

    python -m coach.peekreplay          # write data/peeks/replay_<map>.json
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from coach import setups
from coach.paths import ROOT

OUT = ROOT / "data" / "peeks"
CLIENT_CFG = "cs2coach_peekreplay"
WINS_NEEDED = 2
MIN_REPS = 10                  # reps needed for a head-first score (as gamelog.PEEK_MIN_COUNT)
STURDY = (300, 100)            # self-test: the bot playing me starts at this HP and armor (PeekReplay.Hp.cs)
AWAY = {"timeout_afk"}         # results of a rep he was not there for (menu, AFK): no rep at all
FLICK_DEG = 20.0              # his view this far off me: not on me yet (the flick starts after)
REACT_DEFAULT, REACT_MIN, REACT_MAX = 0.3, 0.15, 0.6
FALLBACK_GUN = "weapon_ak47"
TEST_MAP = "de_dust2"          # the self-test's map (tools/peekserver/e2e.py)
RIFLES = {"weapon_ak47", "weapon_m4a1", "weapon_m4a1_silencer", "weapon_sg556", "weapon_aug", "weapon_famas",
          "weapon_galilar", "weapon_awp"}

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


def keys_cfg(what: str, module: str, prefix: str, again: str) -> str:
    """A server drill's client cfg, run before it connects: F6 / F7 talk to the plugin
    (css_<prefix>_again, css_<prefix>_next)."""
    return (f"// cs2-coach: keys for the {what} drill (generated by coach.{module})\n"
            f'bind "F6" "css_{prefix}_again"\n'
            f'bind "F7" "css_{prefix}_next"\n'
            f'echo "[cs2-coach] {what}: F6 = {again}, F7 = next spot"\n')


def client_cfg() -> str:
    return keys_cfg("replayed peek", "peekreplay", "peek", "this duel again")


def session(mp: str, wins_needed: int = WINS_NEEDED, folder: Path = OUT) -> dict:
    """The drill's part of the plugin's session.json (coach.serverdrills.write_session)."""
    return {"wins_needed": wins_needed, "spots": json.loads(replay_file(mp, folder).read_text())}


def score(rs: list[dict], wins: list[tuple[float, float]] | None = None, slack: float = 5.0) -> dict:
    """Duel win % and head-first % of the reps (inside the drill windows, if given)."""
    def inside(r: dict) -> bool:
        return wins is None or any(a - slack <= r.get("t", 0) <= b + slack for a, b in wins)
    mine = [r for r in rs if "result" in r and inside(r)]
    reps = [r for r in mine if r["result"] not in AWAY]
    ends = [r for r in rs if r.get("event") in ("complete", "timeup")]
    won = sum(bool(r.get("won")) for r in reps)
    hit = [r for r in reps if r.get("head_first") is not None]
    head = sum(bool(r["head_first"]) for r in hit)
    end = ends[-1] if ends else {}
    complete = end.get("event") == "complete"
    # Enough reps, or the plugin ended the session (cleared or time up): score what there is.
    # A rep with no hit on him (a loss, a timeout) has no first hit on the head.
    return {
        "reps": len(reps), "won": won, "won_pct": pct(won, len(reps)), "away": len(mine) - len(reps),
        "peeks": len(hit), "head_first": head, "hit_head_pct": pct(head, len(hit)),
        "head_first_pct": pct(head, len(reps)) if len(reps) >= MIN_REPS or end else None,
        "cleared": end.get("cleared"), "spots": end.get("spots"), "complete": complete,
        "ended": end.get("event"), "ended_t": end.get("t"),
    }


def pct(n: int, of: int) -> float | None:
    return round(100 * n / of, 1) if of else None


# ---- the headless self-test (coach.serverdrills.SelfTest, tools/peekserver/e2e.py)

FAIR_RANGE = 800.0  # the bot playing me and his killer find each other within this (units)


def gap(spot: dict) -> float:
    """How far apart the two stood when the duel ended (0 for a spot with no paths)."""
    me, killer = spot.get("me_frames"), spot.get("frames")
    return math.dist(me[-1][1:3], killer[-1][1:3]) if me and killer else 0.0


def pick(spots: list[dict], n: int) -> list[dict]:
    """The `n` spots a bot playing me can win (all real duels): I had a rifle, the killer was hurt,
    and they ended up close: bots 1500 units apart never saw each other (timeout_unseen, 2026-12-18)."""
    return sorted(spots, key=lambda s: (s["me"]["weapon"] not in RIFLES, gap(s) > FAIR_RANGE,
                                        s["killer"].get("health") or 100))[:n]


def test_stage(tmp: Path, n: int) -> dict:
    """`n` winnable spots of TEST_MAP into tmp/peeks/; the session opts: those, one win a spot."""
    (tmp / "peeks").mkdir(exist_ok=True)
    spots = pick(json.loads(replay_file(TEST_MAP).read_text()), n)
    replay_file(TEST_MAP, tmp / "peeks").write_text(json.dumps(spots))
    return {"folder": tmp / "peeks", "wins_needed": 1}


def _later(reps: list[dict], i: int) -> bool:
    """Another rep of rep i's spot came after it (the spot was not cleared by it)."""
    return any(r.get("spot") == reps[i].get("spot") for r in reps[i + 1:])


def test_checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """What the bot's reps must show besides the generic checks. Bots hit the body first; the plugin
    tells a spot's next first hit head once it had a body-first win (PeekReplay.cs TestHead)."""
    wins = [(i, r) for i, r in enumerate(reps) if r.get("won")]
    return [
        ("a body-first win was not counted: its spot came up again",
         any(r.get("head_first") is False and r.get("counted") is False and _later(reps, i) for i, r in wins)),
        ("a head-first win counted and cleared its spot (one win a spot)",
         any(r.get("head_first") is True and r.get("counted") is True and not _later(reps, i) for i, r in wins)),
        ("only head-first or one-shot wins counted",
         bool(wins) and all(r.get("counted") is (r.get("head_first") is True or r.get("one_shot") is True) for _, r in wins)),
        ("the bot engaged on his own (replay -> fight)", any(r.get("engage") for r in reps)),
        ("a rep was won by a kill", any(r.get("won") for r in reps)),
        ("a first hit was told head or body", any(r.get("head_first") is not None for r in reps)),
        ("away: the first rep timed out as timeout_afk (no try), the same spot waited for a key, then counted",
         len(reps) > 1 and reps[0].get("result") in AWAY and reps[1].get("spot") == reps[0].get("spot")
         and "idle" in (reps[1].get("away") or []) and (reps[1].get("away_s") or 0) > 0
         and reps[1].get("result") not in AWAY),
        ("rep start HP: the away rep at 1 HP, no armor (Game.Fragile, as the real drill), the rest sturdy",
         bool(reps) and all((r.get("hp"), r.get("armor")) == ((1, 0) if r.get("result") in AWAY else STURDY) for r in reps)),
    ]


def main() -> None:
    for f in write():
        print(f)


if __name__ == "__main__":
    main()
