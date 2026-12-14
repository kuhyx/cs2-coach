"""Pure arithmetic for drill sessions (coach.practice): is a GSI sample on the
drill's map, which time spans were on it, kill counts, and the measured score."""
from __future__ import annotations

from pathlib import Path

from coach.inputs import analyze_log_window

SAMPLE_GAP = 30.0        # seconds; longer silence between GSI posts breaks "on map" time


def on_target(a: dict, s: dict) -> bool:
    if a.get("modes"):
        return s.get("mode") in a["modes"]
    if a.get("mode"):
        return s.get("mode") == a["mode"]
    want, got = a.get("map"), str(s.get("map") or "")
    if not want or not got:
        return False
    return got == want or got.endswith("/" + want) or (a.get("id") is not None and str(a["id"]) in got)



def windows(a: dict, samples: list[dict], now: float) -> list[tuple[float, float]]:
    """Time spans on the drill map, from consecutive on-target GSI samples."""
    out: list[tuple[float, float]] = []
    prev: dict | None = None
    for s in samples:
        if prev and on_target(a, prev) and s["t"] - prev["t"] <= SAMPLE_GAP:
            end = s["t"]
            if out and abs(out[-1][1] - prev["t"]) < 1e-6:
                out[-1] = (out[-1][0], end)
            else:
                out.append((prev["t"], end))
        prev = s
    if prev and on_target(a, prev):  # still there: count up to the heartbeat window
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
        if not s.get("me") or not on_target(a, s):
            prev_k = prev_hs = None
            continue
        k, h = s.get("kills"), s.get("rhs")
        if isinstance(k, int) and isinstance(prev_k, int) and k > prev_k:
            kills += k - prev_k
        if isinstance(h, int) and isinstance(prev_hs, int) and h > prev_hs:
            hs += h - prev_hs
        prev_k, prev_hs = k, h
    return kills, hs


def score(d: dict, logs: list[Path], wins: list[tuple[float, float]], on_map_s: float, kills: int) -> float | None:
    kind = d.get("score", "self")
    if kind == "kills_10min":
        return round(kills * 600 / on_map_s, 1) if on_map_s >= 60 else None
    if kind == "input":
        r = analyze_log_window(logs, wins)
        return r.get(d["metric"]) if r and r.get("first_shots", 0) >= d.get("min_first_shots", 30) else None
    return None
