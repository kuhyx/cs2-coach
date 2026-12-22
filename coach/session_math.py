"""Pure arithmetic for drill sessions (coach.practice): is a GSI sample on the
drill's map, which time spans were on it, kill counts, the measured score, and a GSI post
turned into a sample."""
from __future__ import annotations

import time
from pathlib import Path

from coach.inputs import SLIDE_MS, analyze_log_window

SAMPLE_GAP = 30.0        # seconds; longer silence between GSI posts breaks "on map" time
MOVING_MAX = 10.0        # the strafe gate's second rule: moving first shots % (pick 1797508443-0)
RELEASE_MAX = 20.0       # its third rule: released (slow, sliding) stops % (review 1797514568-4)
COUNTER_CAP = 59.0       # counter_pct while more moved or released than that: under the gate (60)


def counter_gate(counter_pct: float | None, moving_pct: float | None,
                 release_pct: float | None = None) -> float | None:
    """The strafe drill's metric: counter-strafed first shots %, held under the gate while
    more than MOVING_MAX % of first shots moved or more than RELEASE_MAX % were released
    stops (the gate needs all three)."""
    if counter_pct is None or ((moving_pct is None or moving_pct <= MOVING_MAX)
                               and (release_pct is None or release_pct <= RELEASE_MAX)):
        return counter_pct
    return min(counter_pct, COUNTER_CAP)


def on_target(a: dict, s: dict) -> bool:
    if a.get("modes"):
        return s.get("mode") in a["modes"]
    if a.get("mode"):
        return s.get("mode") == a["mode"]
    want, got = a.get("map"), str(s.get("map") or "")
    if not want or not got:
        return False
    return got == want or got.endswith("/" + want) or (a.get("id") is not None and str(a["id"]) in got)


def on_live(a: dict, s: dict) -> bool:
    """On target and in play: Valve's DM warmup is not (review 1797514568: a 34 s warmup was in
    its on-map time, so in its kills per 10 minutes), nor its end-of-map vote, GSI "gameover"
    (review 1797522606). seen_map and on_map still count them."""
    return on_target(a, s) and not (a.get("drill") == "dm" and s.get("phase") in ("warmup", "gameover"))


def windows(a: dict, samples: list[dict], now: float) -> list[tuple[float, float]]:
    """Time spans on the drill map, from consecutive on-target GSI samples (on_live)."""
    out: list[tuple[float, float]] = []
    prev: dict | None = None
    for s in samples:
        if prev and on_live(a, prev) and s["t"] - prev["t"] <= SAMPLE_GAP:
            end = s["t"]
            if out and abs(out[-1][1] - prev["t"]) < 1e-6:
                out[-1] = (out[-1][0], end)
            else:
                out.append((prev["t"], end))
        prev = s
    if prev and on_live(a, prev):  # still there: count up to the heartbeat window
        end = min(now, prev["t"] + SAMPLE_GAP)
        if out and abs(out[-1][1] - prev["t"]) < 1e-6:
            out[-1] = (out[-1][0], end)
        elif end > prev["t"]:
            out.append((prev["t"], end))
    return out


def inside(t: float, wins: list[tuple[float, float]]) -> bool:
    return any(a <= t <= b for a, b in wins)


def kill_counts(a: dict, samples: list[dict]) -> tuple[int, int]:
    """Kills and headshot kills on target: sum of positive steps (counters reset per match/round)."""
    kills = hs = 0
    prev_k = prev_hs = None
    for s in samples:
        if not s.get("me") or not on_live(a, s):
            prev_k = prev_hs = None
            continue
        k, h = s.get("kills"), s.get("rhs")
        if isinstance(k, int) and isinstance(prev_k, int) and k > prev_k:
            kills += k - prev_k
        if isinstance(h, int) and isinstance(prev_hs, int) and h > prev_hs:
            hs += h - prev_hs
        prev_k, prev_hs = k, h
    return kills, hs


def death_times(a: dict, samples: list[dict]) -> list[float]:
    """When he died on target (the review's frames at deaths, coach.reviewframes): the GSI post
    after his last own one before his deaths counter rose. That post is the death itself, or the
    view leaving him for the one he watches until he respawns."""
    out: list[float] = []
    deaths: int | None = None
    after: float | None = None
    for s in samples:
        d = s.get("deaths")
        if not on_live(a, s):
            deaths = None
        elif not (s.get("me") and isinstance(d, int)):
            after = s["t"] if after is None else after
        else:
            if deaths is not None and d > deaths:
                out.append(round(after if after is not None else s["t"], 2))
            deaths, after = d, None
    return out


def kill_times(a: dict, samples: list[dict]) -> list[float]:
    """When he killed on target (the review's frames: did a kill follow the shot): each of his
    own GSI posts whose kills counter rose."""
    out: list[float] = []
    kills: int | None = None
    for s in samples:
        k = s.get("kills")
        if not on_live(a, s):
            kills = None
        elif s.get("me") and isinstance(k, int):
            if kills is not None and k > kills:
                out.append(round(s["t"], 2))
            kills = k
    return out


def gun_times(a: dict, samples: list[dict]) -> list[list]:
    """[unix time, gun] each time the gun in his hands changed on target (the review's frames)."""
    out: list[list] = []
    for s in samples:
        g = s.get("gun")
        if on_live(a, s) and s.get("me") and g and (not out or out[-1][1] != g):
            out.append([round(s["t"], 2), g])
    return out


def score(d: dict, logs: list[Path], wins: list[tuple[float, float]], on_map_s: float, ev: dict) -> float | None:
    kind = d.get("score", "self")
    if d.get("metric") == "rungs_cleared":  # Recoil Master's chat lines (sets ev["log"]); he confirms it
        from coach import rmladder
        return rmladder.score(d, logs, wins, ev)
    if kind == "kills_10min":
        return round(ev["kills"] * 600 / on_map_s, 1) if on_map_s >= 60 else None
    if kind == "input":
        r = analyze_log_window(logs, wins, slide_ms=SLIDE_MS)  # a release still sliding is moving
        if not r or r.get("first_shots", 0) < d.get("min_first_shots", 30):
            return None
        v = r.get(d["metric"])
        return counter_gate(v, r.get("moving_pct"), r.get("release_pct")) if d["metric"] == "counter_pct" else v
    return None


def gsi_sample(body: dict) -> dict:
    """One GSI post as a session sample: map, mode, whether it is him, kill counts, his health
    ("hp", coach.dmoffgun), the gun in his hands (player_weapons: the one whose state is active)
    and its "ammo" in the magazine (coach.dmbursts), his "team" (coach.dmside); with player_position his
    "pos" (feet) and view "fwd" (a unit vector), for coach.dmspots."""
    m, p, prov = body.get("map") or {}, body.get("player") or {}, body.get("provider") or {}
    st, ms = p.get("state") or {}, p.get("match_stats") or {}
    w = next((w for w in (p.get("weapons") or {}).values() if isinstance(w, dict) and w.get("state") == "active"), {})
    return {
        "t": time.time(), "map": m.get("name"), "mode": m.get("mode"), "phase": m.get("phase"),
        "me": bool(p.get("steamid")) and p.get("steamid") == prov.get("steamid"),
        "activity": p.get("activity"), "kills": ms.get("kills"), "deaths": ms.get("deaths"),
        "rk": st.get("round_kills"), "rhs": st.get("round_killhs"), "money": st.get("money"), "hp": st.get("health"),
        "gun": w.get("name"), "ammo": w.get("ammo_clip"), "team": p.get("team"),
    } | {k: v for k, key, n in (("pos", "position", 0), ("fwd", "forward", 3)) if (v := _xyz(p.get(key), n))}


def _xyz(text: object, digits: int) -> list[float] | None:
    """GSI's "x, y, z" as [x, y, z] rounded to `digits`; None if it is not one."""
    try:
        v = [round(float(c), digits) for c in str(text).split(",")]
    except ValueError:
        return None
    return v if len(v) == 3 else None
