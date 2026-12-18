"""Counter-strafe analysis from an input log written by coach.inputrec.

For every *first* shot (mouse1 with no mouse1 in the previous 500 ms) it classifies:
  still    - no movement key in the last 300 ms
  moving   - a movement key still held at the shot (inaccurate shot)
  counter  - strafe key released and the opposite key tapped right before the shot (correct)
  release  - key released without a counter-tap (slower stop; sliding)
With `slide_ms` (the strafe drill's console score) a release shot sooner than that after the
release counts as moving: friction alone has not yet slowed him to accurate speed (SLIDE_MS).
A click during a session of a drill without shooting (min_shots 0: flow, timings; the knife out)
is no first shot, in every count (review 1797515461: 14 knife swings read as 92.9 % moving).
Usage: python -m coach.inputs [LOG.csv.gz ...]   (default: newest log)
"""
from __future__ import annotations

import gzip
import json
import re
import statistics
import sys
from pathlib import Path

from coach.inputrec import INPUTS
from coach.paths import ROOT

DRILLS = ROOT / "drills" / "drills.json"

MOVE = {"w": "s", "s": "w", "a": "d", "d": "a"}
FIRST_GAP, RECENT, COUNTER_WIN = 500, 300, 120
SLIDE_MS = 200  # full speed to 34 % (coach.analyze's accurate speed) by friction alone:
#                ln(1 / 0.34) / sv_friction 5.2 = 0.21 s, the same for every gun


def no_shot_windows() -> list[tuple[float, float]]:
    """(start, end) of every recorded session, dropped ones too, of a drill without shooting."""
    from coach import history  # history -> serverdrills -> session_math -> inputs
    try:
        quiet = {d["id"] for d in json.loads(DRILLS.read_text())["drills"] if d.get("min_shots") == 0}
    except (OSError, ValueError, KeyError, TypeError):
        return []
    return [(r["started"], r["ended"]) for r in history.load()
            if r.get("drill") in quiet and isinstance(r.get("started"), (int, float))
            and isinstance(r.get("ended"), (int, float))]


def analyze_log(path: Path, windows: list[tuple[float, float]] | None = None,
                shots: list[tuple[float, str]] | None = None, slide_ms: int | None = None,
                skip: list[tuple[float, float]] | None = None, stops: list[int] | None = None,
                stop_at: dict[float, int] | None = None) -> dict:
    """Classify first shots. With `windows` (unix time spans), only shots inside them count,
    and a `shots` list gets each one's (unix time, class), a `stop_at` dict each stopped one's
    stop to shot ms by its unix time (the review's frames); a log still being written is
    read up to its last flushed block. Clicks inside `skip` (default: no_shot_windows()) are
    no shots, only counted as "no_shot_clicks". A `stops` list gets each stop's ms to the shot."""
    skip = no_shot_windows() if skip is None else skip
    quiet = 0
    anchor: tuple[float, int] | None = None
    down: dict[str, int] = {}
    last_release: dict[str, int] = {}
    last_press: dict[str, int] = {}
    last_shot = -10**9
    counts = {"still": 0, "moving": 0, "counter": 0, "release": 0}
    stop_to_shot: list[int] = []
    u = None

    def hit(c: str, ms: int | None = None) -> None:
        counts[c] += 1
        if shots is not None and u is not None:
            shots.append((u, c))
        if ms is not None:
            stop_to_shot.append(ms)
            if stop_at is not None and u is not None:
                stop_at[u] = ms
    for line in _lines(path):
        if line.startswith("# anchor"):
            m = re.search(r"unix=([\d.]+) xtime=(\d+)", line)
            anchor = (float(m.group(1)), int(m.group(2))) if m else None
            continue
        if line.startswith("#"):
            continue
        t_s, kind, code, *_ = line.rstrip("\n").split(",")
        t = int(t_s)
        if kind == "k+" and code in MOVE:
            down[code] = t
            last_press[code] = t
        elif kind == "k-" and code in MOVE:
            down.pop(code, None)
            last_release[code] = t
        elif kind == "b+" and code == "1":
            first = t - last_shot > FIRST_GAP
            last_shot = t
            if not first:
                continue
            at = anchor[0] + (t - anchor[1]) / 1000 if anchor else None
            if windows is not None:
                u = at
                if u is None or not any(a <= u <= b for a, b in windows):
                    continue
            if at is not None and any(a <= at <= b for a, b in skip):
                quiet += 1
                continue
            held = [k for k in down if MOVE[k] not in down]
            if held:
                hit("moving")
                continue
            recent = [k for k, rt in last_release.items() if t - rt <= RECENT]
            if not recent:
                hit("still")
                continue
            # counter-strafe = a key released while/just before its opposite was tapped
            pairs = [k for k in recent if MOVE[k] in last_press
                     and abs(last_press[MOVE[k]] - last_release[k]) <= COUNTER_WIN]
            if pairs:
                k = MOVE[pairs[0]]  # the counter key; its release = moment of stop
                hit("counter", t - last_release.get(k, last_release[pairs[0]]))
            else:
                dt = t - max(last_release[k] for k in recent)
                hit("moving" if slide_ms is not None and dt < slide_ms else "release", dt)
    if stops is not None:
        stops += stop_to_shot
    n = sum(counts.values())
    pct = {k: round(100 * v / n, 1) if n else None for k, v in counts.items()}
    return {
        "log": path.name, "first_shots": n, "counts": counts, **{f"{k}_pct": v for k, v in pct.items()},
        "counter_of_moving_stops_pct": round(100 * counts["counter"] / max(counts["counter"] + counts["release"] + counts["moving"], 1), 1),
        "median_stop_to_shot_ms": statistics.median(stop_to_shot) if stop_to_shot else None,
        "no_shot_clicks": quiet,
    }


def _lines(path: Path):
    try:
        with gzip.open(path, "rt") as f:
            yield from f
    except (EOFError, gzip.BadGzipFile):
        return


def input_events(paths: list[Path], lo: float, hi: float):
    """(unix_t, kind, code) for every logged event in [lo, hi]. Tolerates a log still being written."""
    for p in paths:
        anchor: tuple[float, int] | None = None
        try:
            with gzip.open(p, "rt") as f:
                for line in f:
                    if line.startswith("# anchor"):
                        m = re.search(r"unix=([\d.]+) xtime=(\d+)", line)
                        anchor = (float(m.group(1)), int(m.group(2))) if m else None
                        continue
                    if anchor is None or line.startswith("#"):
                        continue
                    parts = line.split(",", 3)
                    t = anchor[0] + (int(parts[0]) - anchor[1]) / 1000
                    if lo <= t <= hi:
                        yield t, parts[1], parts[2]
        except (EOFError, OSError, ValueError, gzip.BadGzipFile):
            continue  # live file: keep what was readable


def analyze_log_window(logs: list[Path], wins: list[tuple[float, float]],
                       shots: list[tuple[float, str]] | None = None, slide_ms: int | None = None,
                       stop_at: dict[float, int] | None = None) -> dict | None:
    """Counter-strafe stats for first shots inside the drill windows only; a `shots` list gets
    each one's (unix time, class), in time order. `slide_ms`, `stop_at`: as in analyze_log."""
    if not logs or not wins:
        return None
    counts = {"still": 0, "moving": 0, "counter": 0, "release": 0}
    skip = no_shot_windows()
    stops: list[int] = []
    for p in logs:
        for k, v in analyze_log(p, wins, shots, slide_ms, skip, stops, stop_at)["counts"].items():
            counts[k] += v
    if shots:
        shots.sort()
    n = sum(counts.values())
    if not n:
        return None
    moved = counts["counter"] + counts["release"] + counts["moving"]  # his stops from movement
    return {"first_shots": n, **{f"{k}_pct": round(100 * v / n, 1) for k, v in counts.items()},
            "counter_of_moving_stops_pct": round(100 * counts["counter"] / moved, 1) if moved else None,
            "median_stop_to_shot_ms": statistics.median(stops) if stops else None}


def main() -> None:
    logs = [Path(p) for p in sys.argv[1:]] or sorted(INPUTS.glob("*.csv.gz"))[-1:]
    if not logs:
        raise SystemExit("no input logs yet (they appear after a CS2 session)")
    for p in logs:
        print(json.dumps(analyze_log(p), indent=1))


if __name__ == "__main__":
    main()
