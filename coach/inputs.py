"""Counter-strafe analysis from an input log written by coach.inputrec.

For every *first* shot (mouse1 with no mouse1 in the previous 500 ms) it classifies:
  still    - no movement key in the last 300 ms
  moving   - a movement key still held at the shot (inaccurate shot)
  counter  - strafe key released and the opposite key tapped right before the shot (correct)
  release  - key released without a counter-tap (slower stop; sliding)
A counter too (idea 1798650748-4, coach.countertap): a tap clicked so late that the run key's release is over 300 ms
old (late_pct marks it), and one whose key is still down at the shot, unless his replayed speed (coach.movesim) is
still over 34 %: that stays moving. Its stop to shot is from the tap, the key has not come up yet.
With `slide_ms` (the strafe drill's console score) a release shot sooner than that after the
release counts as moving: friction alone has not yet slowed him to accurate speed (SLIDE_MS).
Deathmatch passes FAST_RELEASE_MS. Stop to shot has a median over all stops and one each for
counter and release stops (a release counted as moving still counts there), to show the slide.
Moving first shots are split by key (review 1797522606: running into a fight on W is not shooting
mid-strafe, and the fixes differ): "ad" if an A/D key moved him (held, or, for a fast release, the
key let go last; a diagonal W+A is A/D: it needs the strafe's counter-tap too), else "ws"; a
`moved_at` dict gets each moving one's key by its unix time (coach.dmfault, the strip's fault).
A click during a session of a drill without shooting (min_shots 0: flow, timings; the knife out)
is no first shot, in every count (review 1797515461: 14 knife swings read as 92.9 % moving).
late_pct (idea 1797772856-1, the strafe drill's LATE): first shots counted counter here whose tap came 150 to
500 ms before the shot (coach.strafelate.late), a % of all first shots; a part of counter_pct, the counts unchanged.
`dead` (DM, coach.dmdead): spans he was dead in; a first shot in one is no shot, only counted as "dead_clicks".
Usage: python -m coach.inputs [LOG.csv.gz ...]   (default: newest log)
"""
from __future__ import annotations

import gzip
import json
import re
import statistics
import sys
from pathlib import Path

from coach import countertap, drillplan, movesim, strafelate
from coach.inputrec import INPUTS
from coach.paths import ROOT

DRILLS = ROOT / "drills" / "drills.json"

MOVE = {"w": "s", "s": "w", "a": "d", "d": "a"}
FIRST_GAP, RECENT, COUNTER_WIN = 500, 300, 120
SLIDE_MS = 200  # full speed to 34 % (coach.analyze's accurate speed) by friction alone:
#                ln(1 / 0.34) / sv_friction 5.2 = 0.21 s, the same for every gun
FAST_RELEASE_MS = 80  # DM (review 1797522104: 22 of 66 first shots were releases, a rifle still slides)


def no_shot_windows() -> list[tuple[float, float]]:
    """(start, end) of every recorded session, dropped ones too, of a drill without shooting."""
    from coach import history  # history -> serverdrills -> session_math -> inputs
    try:
        quiet = {d["id"] for d in drillplan.read(DRILLS)["drills"] if d.get("min_shots") == 0}
    except (OSError, ValueError, KeyError, TypeError):
        return []
    return [(r["started"], r["ended"]) for r in history.load()
            if r.get("drill") in quiet and isinstance(r.get("started"), (int, float))
            and isinstance(r.get("ended"), (int, float))]


def analyze_log(path: Path, windows: list[tuple[float, float]] | None = None,
                shots: list[tuple[float, str]] | None = None, slide_ms: int | None = None,
                skip: list[tuple[float, float]] | None = None, stops: dict[str, list[int]] | None = None,
                stop_at: dict[float, int] | None = None, moved_at: dict[float, str] | None = None,
                dead: list[tuple[float, float]] | None = None) -> dict:
    """Classify first shots. With `windows` (unix time spans), only shots inside them count,
    and a `shots` list gets each one's (unix time, class), a `stop_at` dict each stopped one's
    stop to shot ms by its unix time (the review's frames); a log still being written is
    read up to its last flushed block. Clicks inside `skip` (default: no_shot_windows()) are
    no shots, only counted as "no_shot_clicks". A `stops` dict gets each stop's ms to the shot
    in its list by how he stopped, "counter" or "release"."""
    skip = no_shot_windows() if skip is None else skip
    quiet = gone = 0
    anchor: tuple[float, int] | None = None
    down: dict[str, int] = {}
    last_release: dict[str, int] = {}
    last_press: dict[str, int] = {}
    last_shot = -10**9
    sim = movesim.Speed()
    counts = {"still": 0, "moving": 0, "counter": 0, "release": 0}
    stop_to_shot: dict[str, list[int]] = {"counter": [], "release": []}
    keys = {"ws": 0, "ad": 0}  # moving first shots by the key that moved him
    late = 0  # counter taps 150 to 500 ms before the shot
    u = None

    def hit(c: str, ms: int | None = None, how: str = "counter", moved: str = "") -> None:
        counts[c] += 1
        if c == "moving":
            keys[key := "ad" if set(moved) & {"a", "d"} else "ws"] += 1
            if moved_at is not None and u is not None:
                moved_at[u] = key
        if shots is not None and u is not None:
            shots.append((u, c))
        if ms is not None:
            stop_to_shot[how].append(ms)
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
        if kind in ("k+", "k-"):
            sim.feed(t, kind, code)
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
            if dead and at is not None and any(a <= at < b for a, b in dead):
                gone += 1  # dead: the click fires nothing
                continue
            held = [k for k in down if MOVE[k] not in down]
            tapped = countertap.tap(t, down, last_press, last_release)
            if held:
                if tapped and sim.speed(t) <= movesim.MOVING:  # the counter key still down
                    hit("counter", t - last_press[tapped])
                else:
                    hit("moving", moved="".join(held))
                continue
            recent = [k for k, rt in last_release.items() if t - rt <= RECENT]
            if not recent:
                hit("still")
                continue
            # counter-strafe = a key released while/just before its opposite was tapped
            pairs = [k for k in recent if MOVE[k] in last_press
                     and abs(last_press[MOVE[k]] - last_release[k]) <= COUNTER_WIN]
            if pairs or tapped:
                k = MOVE[pairs[0]] if pairs else tapped  # the counter key; its release = moment of stop
                hit("counter", t - last_release.get(k, last_release[MOVE[k]]))
                late += strafelate.late(t - last_press[k])
            else:
                k = max(recent, key=lambda r: last_release[r])  # the key let go last
                dt = t - last_release[k]
                hit("moving" if slide_ms is not None and dt < slide_ms else "release", dt, "release", k)
    if stops is not None:
        for k, v in stop_to_shot.items():
            stops.setdefault(k, []).extend(v)
    n = sum(counts.values())
    pct = {k: round(100 * v / n, 1) if n else None for k, v in counts.items()}
    return {
        "log": path.name, "first_shots": n, "counts": counts, **{f"{k}_pct": v for k, v in pct.items()},
        "moving_keys": keys, **by_key(keys, n), "late": late, "late_pct": round(100 * late / n, 1) if n else None,
        "counter_of_moving_stops_pct": round(100 * counts["counter"] / max(counts["counter"] + counts["release"] + counts["moving"], 1), 1),
        **medians(stop_to_shot), "no_shot_clicks": quiet, "dead_clicks": gone,
    }


def by_key(keys: dict[str, int], n: int) -> dict:
    """Moving first shots on W/S and on A/D, each a % of all first shots (together moving_pct)."""
    return {f"moving_{k}_pct": round(100 * v / n, 1) if n else None for k, v in keys.items()}


def medians(stops: dict[str, list[int]]) -> dict:
    """Median stop to shot ms of every stop, and of the counter and the release stops apart."""
    def med(v: list[int]) -> float | None:
        return statistics.median(v) if v else None
    return {"median_stop_to_shot_ms": med([m for v in stops.values() for m in v]),
            "median_counter_stop_ms": med(stops.get("counter", [])),
            "median_release_stop_ms": med(stops.get("release", []))}


def _lines(path: Path):
    try:
        with gzip.open(path, "rt") as f:
            yield from f
    except (EOFError, FileNotFoundError, gzip.BadGzipFile):  # none written: no key was pressed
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
                       stop_at: dict[float, int] | None = None, moved_at: dict[float, str] | None = None,
                       dead: list[tuple[float, float]] | None = None) -> dict | None:
    """Counter-strafe stats for first shots inside the drill windows only; a `shots` list gets
    each one's (unix time, class), in time order. `slide_ms`, `stop_at`, `moved_at`, `dead`: as in analyze_log
    (with `dead`, "dead_clicks" holds the first shots dropped)."""
    if not logs or not wins:
        return None
    counts = {"still": 0, "moving": 0, "counter": 0, "release": 0}
    skip = no_shot_windows()
    stops: dict[str, list[int]] = {}
    keys = {"ws": 0, "ad": 0}
    late = gone = 0
    for p in logs:
        one = analyze_log(p, wins, shots, slide_ms, skip, stops, stop_at, moved_at, dead)
        late, gone = late + one["late"], gone + one["dead_clicks"]
        for k, v in one["counts"].items():
            counts[k] += v
        for k, v in one["moving_keys"].items():
            keys[k] += v
    if shots:
        shots.sort()
    n = sum(counts.values())
    if not n:
        return None
    moved = counts["counter"] + counts["release"] + counts["moving"]  # his stops from movement
    return {"first_shots": n, **{f"{k}_pct": round(100 * v / n, 1) for k, v in counts.items()},
            "counter_of_moving_stops_pct": round(100 * counts["counter"] / moved, 1) if moved else None,
            "late_pct": round(100 * late / n, 1), **by_key(keys, n), **medians(stops)} | ({} if dead is None else {"dead_clicks": gone})


def main() -> None:
    logs = [Path(p) for p in sys.argv[1:]] or sorted(INPUTS.glob("*.csv.gz"))[-1:]
    if not logs:
        raise SystemExit("no input logs yet (they appear after a CS2 session)")
    for p in logs:
        print(json.dumps(analyze_log(p), indent=1))


if __name__ == "__main__":
    main()
