"""Replayed peek drill: lost duels for the PeekReplay plugin, and its results scored.

For the dedicated server (tools/peekserver/): per map, the spots with a demo trace (coach.duels),
most deaths first, as data/peeks/replay_<map>.json. Each spot carries where I stood
4 s before I died, my gun/health/armor, the killer's gun/health/armor and his
path at 16 Hz, when he opened fire and how fast he reacted.

coach.serverdrills writes csgo/peekreplay/session.json (id, minutes; session() here: wins needed, spots).
The plugin appends one JSON line per rep to csgo/peekreplay/results.jsonl:

    {"t", "session", "map", "spot", "label", "result": "won|won_moving|lost|timeout_<why>", "won",
     "head_first": true|false|null, "counted", "my_hits", "shots", "dist", "engage", "secs",
     "away": ["idle"|"scoreboard", ...]|null, "away_s", "hp", "armor", "speed": float|null, "limit",
     "moving": bool|null, "stop": "counter|release|still|moving"|null, "stop_ms", "hint", "run",
     "dmg_dealt", "bot_hp_end", "saw_t", "first_shot_t", "bot_first_shot_t" (coach.peekduel), ...}
"hint": the rep showed where the fight was (PeekReplay.Hint.cs), so a win of it is not "counted".
"stage", "stage_moved", "stage_win", "killer_helmet": the spot's difficulty ladder (coach.peekstage).
"run": its spot's try in a row; a miss brings the spot again at once, up to 3 (Model.cs Progress.Next).
"varied", "jitter_s", "hold_s", "react_s": the killer's timing, varied once a spot has a counted win (coach.peekjitter).
"hp" and "armor" are what he started the rep with, read a tick after the plugin set them: 1 HP, no
armor (Game.Fragile), [1797519465-3]. A spot's "other": a second enemy's path (coach.peekother).

A timeout tells why (plugins/PeekReplay/PeekReplay.Away.cs): timeout_unseen (neither ever
spotted the other), timeout_noshot (no shot from me), timeout_missed (shots, no hit),
timeout_hit (hits, no kill), timeout_afk (after first sight: no key, turn or shot in its last 6 s, or the
scoreboard held; no try, the same spot again). No input for 3 s before a rep, 2 s in one before
first sight (it is Placed again, no row), or the scoreboard held: it waits for a key or a shot; the
next row's "away" and "away_s" tell it.
"spray_miss", [1797596495-0] (review 1797596495: reps of 15, 13 and 7 shots, no hit): in the fight, 5
bullets with no hit while the bot is over 900 u away, 8 closer, end the rep, a loss ("BURST 2-3, then
reset"; not with an AWP or Scout). "dist" is his distance to the bot at his last shot of the rep.
"pistol_spam" (a loss) and "tap_gap_ms": a pistol at range, one tap then the reset (coach.peekpistol).
"swapped", "rearms", "off_gun", "rearm_s": off the match gun he is put back on it, and its win is not counted (coach.peekgun).
    {"t", "session", "map", "event": "timeup", "cleared", "spots", "lap", "cleared_after"}

Laps, [1797519465-4] (review 1797519465: all 9 spots cleared after about 4 of his 10 minutes, and spot 1
with 3 timeouts got the same 2 wins as Palace, won in one shot): once every spot is cleared, the next lap
has only the spots with a miss in the last one (a loss, a timeout or a body-first win; none: all), each
LAP_WINS head-first wins in a row (a miss starts it again). Each rep row has its "lap". So the session
ends on "timeup", unless another map has duels not cleared that day (session "more_maps", coach.refill.more;
kuhy, 2026-12-18: "I still had like solid 70 minutes left ... practicing OTHER lost duels I had on OTHER
MAPS"): then lap 1 cleared ends it "complete", the coach logs it and starts the drill on that map for the
day's minutes left (coach.refill.again). Laps are for the last map.
Which spots a session takes, retired ones and rechecks: coach.peekpool, [1797597201-3].

Only a win with the first hit on the head, or a first hit that killed ("one_shot": an AWP body
shot; kuhy, 2026-12-18: "I have awp so DEMANDING from me that I hit the HEAD with it to pass is
stupid"), goes toward clearing a spot ("counted"), [1797519465-2] (review 1797519465: Connector vs
CTSpawn was cleared with 2 body-first wins); the HUD tells a body-first one "WON, body first: not
counted".

The stop on every rep, [1797519465-5] (review 1797519465: his key log said 46.7 % release stops and
10 % moving, but nothing tied that to the reps): "speed" is his speed at his first shot of the rep,
"limit" his gun's accurate speed (limit(), in each spot of the session), "moving" whether it was
faster, "stop" how he stopped (plugins/PeekReplay/PeekReplay.Stop.cs, as the strafe drill: counter,
release, still or moving; "stop_ms" from the stop to the shot). A moving first shot can't be head first: its
win doesn't clear the spot. Nor one released under 80 ms before it, [1797597201-0] (review 1797597201: 30.4 %
of first shots moving, 1.3 % counter-strafed, every head-first win counted): such a win is "won_moving".

score() reads those lines back: duel win %, head-first % (the drill gate: of all
reps on a spot's top stage (coach.peekstage), won, lost or timed out, the first hit was on the head and the first shot not on the move, no won_moving;
a duel he never took counts against it, [1797519465-0]). moving_pct (of the reps with a shot) is
in the gate too, as the strafe drill's: past MOVING_MAX, head_first_pct counts at most HEAD_CAP. Reps whose result is in AWAY (a timeout from
a menu or AFK) are left out of every count, as "away". hit_head_pct keeps the old number, of
the reps where I hit him only (as the console version). It scores after MIN_REPS
reps, or once the plugin ended the session: a session always gets a number.

    python -m coach.peekreplay          # write data/peeks/replay_<map>.json
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from coach import peeklate, peeknades, peekother, peekpool, peekstage, setups
from coach.analyze import MAX_SPEED, MOVING_FRACTION
from coach.paths import ROOT
from coach.session_math import MOVING_MAX
from coach.weapons import classname

OUT = ROOT / "data" / "peeks"
CLIENT_CFG = "cs2coach_peekreplay"
WINS_NEEDED = 2
LAP_WINS = 3                   # after the first lap: head-first wins in a row a spot needs
MIN_REPS = 10                  # reps needed for a head-first score (as gamelog.PEEK_MIN_COUNT)
WON_MOVING = "won_moving"     # a win opened on the move (PeekReplay FirstStop.cs): not head first
AWAY = peekpool.AWAY          # results of a rep he was not there for (menu, AFK): no rep at all
HEAD_CAP = 59.0                # head_first_pct while more than MOVING_MAX % of first shots moved: under the gate
STOPS = ("counter", "release", "still", "moving")
FLICK_DEG = 20.0              # his view this far off me: not on me yet (the flick starts after)
REACT_DEFAULT, REACT_MIN, REACT_MAX = 0.3, 0.15, 0.6
FALLBACK_GUN = "weapon_ak47"
RIFLES = {"weapon_ak47", "weapon_m4a1", "weapon_m4a1_silencer", "weapon_sg556", "weapon_aug", "weapon_famas",
          "weapon_galilar", "weapon_awp"}


def limit(weapon: str) -> float:
    """Speed (units/s) above which a shot with `weapon` (weapon_ classname) counts as moving."""
    return round(MAX_SPEED.get(weapon.removeprefix("weapon_"), 230) * MOVING_FRACTION, 1)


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
    me |= {"pos": [x, y, z], "ang": [pitch, yaw], "nades": d.get("held", [])}
    return {
        "label": f"{pretty(s['mine'])} vs {pretty(s['theirs'])}", "count": s["count"],
        "me": me, "killer": _side(tr.get("killer") or {}, d.get("weapon")),
        "frames": [[f["t"], *f["killer"]] for f in frames],
        "me_frames": [[f["t"], *f["me"]] for f in frames],  # my path: the self-test's bot walks it
        "engage_t": first_shot, "react_s": reaction(frames, first_shot),
    } | peekother.spot(tr)


def spots(matches: list[dict]) -> dict[str, list[dict]]:
    """map -> replay spots, most deaths first; only duels with a trace, all of them (coach.peekpool picks)."""
    traced = [m | {"lost_duels": peeknades.traced(m)} for m in matches]
    out: dict[str, list[dict]] = {}
    for mp, ss in setups.spots(traced, cap=None).items():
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


def replay_maps(maps: list[str], folder: Path = OUT, past: list[dict] | None = None) -> list[str]:
    """Those of `maps` that have replay spots, not all retired."""
    return [m for m in maps if replay_file(m, folder).exists()
            and peekpool.live(json.loads(replay_file(m, folder).read_text()), m, WINS_NEEDED, past)]


def keys_cfg(what: str, module: str, prefix: str, again: str) -> str:
    """A server drill's client cfg, run before it connects: F6 / F7 talk to the plugin
    (css_<prefix>_again, css_<prefix>_next)."""
    return (f"// cs2-coach: keys for the {what} drill (generated by coach.{module})\n"
            f'bind "F6" "css_{prefix}_again"\n'
            f'bind "F7" "css_{prefix}_next"\n'
            f'echo "[cs2-coach] {what}: F6 = {again}, F7 = next spot"\n')


def client_cfg() -> str:
    return keys_cfg("replayed peek", "peekreplay", "peek", "this duel again")


def session(mp: str, wins_needed: int = WINS_NEEDED, folder: Path = OUT, lap_wins: int = LAP_WINS,
            plugin_minutes: float | None = None, more_maps: bool = False, past: list[dict] | None = None,
            start_spot: int = 0) -> dict:
    """The drill's part of the plugin's session.json (coach.serverdrills.write_session). `plugin_minutes`:
    the plugin's clock, when not the coach's (the self-test's times up before the coach logs it). `past`:
    his earlier sessions (coach.peekpool.past, the default; the self-test: none). `start_spot`: 1-based,
    a crash resumed (coach.history.resume)."""
    took, plan = peekpool.pick(json.loads(replay_file(mp, folder).read_text()), mp, wins_needed, past)
    spots = [s | {"limit": limit((m := s.get("me") or {}).get("weapon") or FALLBACK_GUN), "nades": m.get("nades", [])} for s in took]
    return {"wins_needed": wins_needed, "lap_wins": lap_wins, "spots": spots, "plan": plan} \
        | ({"minutes": plugin_minutes} if plugin_minutes else {}) | ({"more_maps": True} if more_maps else {}) \
        | ({"start_spot": start_spot} if start_spot else {})


def score(rs: list[dict], wins: list[tuple[float, float]] | None = None, slack: float = 5.0) -> dict:
    """Duel win % and head-first % of the reps (inside the drill windows, if given)."""
    def inside(r: dict) -> bool:
        return wins is None or any(a - slack <= r.get("t", 0) <= b + slack for a, b in wins)
    mine = [r for r in rs if "result" in r and inside(r)]
    reps = [r for r in mine if r["result"] not in AWAY]
    ends = [r for r in rs if r.get("event") in ("complete", "timeup")]
    won = sum(bool(r.get("won")) for r in reps)
    hit = [r for r in reps if r.get("head_first") is not None]
    shot = [r for r in reps if r.get("moving") is not None]  # rows before the stop was logged: none
    moving = sum(peeklate.moving(r) for r in shot)
    head = sum(bool(r["head_first"]) and r.get("moving") is not True and r["result"] != WON_MOVING for r in hit if peekstage.top(r))
    end = ends[-1] if ends else {}
    complete = end.get("event") == "complete"
    # Enough reps, or the plugin ended the session (time up; before laps, all cleared too): score what there is.
    # A rep with no hit on him (a loss, a timeout) has no first hit on the head.
    enough = len(reps) >= MIN_REPS or bool(end)
    moving_pct = pct(moving, len(shot)) if enough else None
    head_pct = pct(head, sum(map(peekstage.top, reps))) if enough else None
    if head_pct is not None and moving_pct is not None and moving_pct > MOVING_MAX:
        head_pct = min(head_pct, HEAD_CAP)
    return {
        "reps": len(reps), "won": won, "won_pct": pct(won, len(reps)), "away": len(mine) - len(reps),
        "peeks": len(hit), "head_first": head, "hit_head_pct": pct(sum(bool(r["head_first"]) for r in hit), len(hit)),
        "head_first_pct": head_pct, **peekstage.low(reps), "shots": len(shot), "moving": moving, "moving_pct": moving_pct,
        "stops": {k: sum(r.get("stop") == k for r in shot) for k in STOPS},
        "cleared": end.get("cleared"), "spots": end.get("spots"), "complete": complete,
        "ended": end.get("event"), "ended_t": end.get("t"),
    }


def pct(n: int, of: int) -> float | None:
    return round(100 * n / of, 1) if of else None


def main() -> None:
    for f in write():
        print(f)


if __name__ == "__main__":
    main()
