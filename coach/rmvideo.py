"""Recoil Master: mode, dot and impacts read off the board in his video (idea 1798652118-0).

Review 1798652118: the map prints none of the three, and the ladder only knew that he had shot a button,
not which one: at 19:07:58 SHOW IMPACTS was off, and the M4A1-S 20/20 five seconds later was credited as
"mode 3, dot 3, impacts on". Both boards are on screen whenever he aims at the target, so once the
recording is closed (coach.sessionreview's job) one frame at each spray's mouse1 press is read:

  left board   a 3x3 of hexagons, rows MODE, SIZE, POS; the green one of a row, from the left 1-3
  right board  a column of 7; the 5th is SHOW IMPACTS, green = on

They are found by their red and green and by that shape, wherever they are on screen; a board partly
hidden, or a row without exactly one green, leaves its setting unread and the spray judged as before. A
setting his key already gave (coach.rmboard) is kept.

The session's ladder is then walked again from the pointers it started with: a rung is cleared only by a
spray whose read settings are that rung's. The pointer is saved, before his next session, only if the walk
without the video gives the session's own result (the logs still say what they said) and nothing has moved
the pointer since. Minutes are never touched. history.jsonl keeps what was measured at the session's end.
"""
from __future__ import annotations

import logging
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from coach import inputrec, keyrec, paths, reviewframes, rmboard, rmgun, rmspawn, sessionvideo, sprayholds, videogaps
from coach import rmladder as R
from coach.inputs import input_events

W, H = 960, 540          # the frame's size here: a hexagon is about 14 px across
WORKERS = 2
IMPACTS = 4              # SHOW IMPACTS in the right board's column, from the top
log = logging.getLogger(__name__)

Hex = tuple[float, float, bool]  # centre x, y, green


def hexes(px: bytes) -> list[Hex]:
    """The red and green hexagon-sized patches of a W x H rgb24 frame."""
    on: dict[int, bool] = {}
    for i in range(W * (H // 6), W * (H * 4 // 5)):  # the boards' band: no HUD, radar or chat
        r, g, b = px[3 * i], px[3 * i + 1], px[3 * i + 2]
        if r > 120 and r - g > 50 and r - b > 30:
            on[i] = False
        elif g > 120 and g - b > 50 and g - r > 15:
            on[i] = True
    out = []
    while on:
        i, green = on.popitem()
        todo, pts, greens = [i], [i], int(green)
        while todo:
            i = todo.pop()
            for j in (i - 1, i + 1, i - W, i + W):
                if j in on:
                    greens += on.pop(j)
                    todo.append(j)
                    pts.append(j)
        xs, ys = [p % W for p in pts], [p // W for p in pts]
        if len(pts) >= 80 and 10 <= max(xs) - min(xs) < 18 and 9 <= max(ys) - min(ys) < 18:
            out.append(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, greens * 2 > len(pts)))
    return out


def _at(hs: list[Hex], x: float, y: float) -> Hex | None:
    return next((h for h in hs if abs(h[0] - x) <= 4 and abs(h[1] - y) <= 4), None)


def _grid(hs: list[Hex]) -> list[list[Hex]] | None:
    """The left board: 3 rows of 3, evenly spaced."""
    for x, y, _ in sorted(hs, key=lambda h: (h[1], h[0])):
        for dx in (b[0] - x for b in hs if 14 <= b[0] - x <= 26 and abs(b[1] - y) <= 4):
            for dy in (b[1] - y for b in hs if 14 <= b[1] - y <= 26 and abs(b[0] - x) <= 4):
                g = [[_at(hs, x + c * dx, y + r * dy) for c in range(3)] for r in range(3)]
                if all(all(row) for row in g):
                    return g
    return None


def _column(hs: list[Hex]) -> list[Hex] | None:
    """The right board: exactly 7 under each other, evenly spaced."""
    for x, _, _ in hs:
        col = sorted((h for h in hs if abs(h[0] - x) <= 4), key=lambda h: h[1])
        gaps = [b[1] - a[1] for a, b in zip(col, col[1:])]
        if len(col) == 7 and min(gaps) >= 14 and max(gaps) - min(gaps) <= 3:
            return col
    return None


def read(px: bytes) -> dict:
    """The settings a frame shows: any of mode, size (the dot), impacts."""
    if len(px) != W * H * 3:
        return {}
    hs, out = hexes(px), {}
    if g := _grid(hs):
        for key, row in zip(("mode", "size"), g):
            lit = [i for i, h in enumerate(row, 1) if h[2]]
            if len(lit) == 1:
                out[key] = lit[0]
    if col := _column(hs):
        out["impacts"] = col[IMPACTS][2]
    return out


def frame(mkv: Path, t: float) -> bytes:
    """The video's frame at t seconds, W x H rgb24 (b"" without it)."""
    try:
        return subprocess.run(["nice", "-n", "19", "ffmpeg", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(mkv),
                               "-frames:v", "1", "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                              capture_output=True, timeout=60, check=False).stdout
    except (OSError, subprocess.TimeoutExpired):
        return b""


def fill(rs: list[dict], hs: list[tuple[float, float]], mkv: Path) -> int:
    """Each spray's unread settings from the frame at its press, into rs; how many sprays got one."""
    dur = reviewframes.duration(mkv)
    start = reviewframes.video_start(mkv, dur) if dur else None
    if start is None:
        return 0
    gaps = videogaps.read(mkv)
    todo = [(r, h[0]) for r in rs if r["of"] >= R.TAP and (h := rmboard._hold(r, hs))
            and start <= h[0] <= start + dur + videogaps.total(gaps) and not videogaps.paused(h[0], gaps)]
    with ThreadPoolExecutor(WORKERS) as pool:
        seen = list(pool.map(lambda x: read(frame(mkv, videogaps.video_t(x[1], start, gaps))), todo))
    for (r, _), got in zip(todo, seen):
        r |= {k: v for k, v in got.items() if r.get(k) is None}
    return sum(bool(s) for s in seen)


def _rows(rec: dict) -> tuple[list[dict], list[tuple[float, float]]]:
    """The session's spray rows and mouse1 holds, as coach.rmladder.score had them at its end."""
    ev = rec["evidence"]
    wins = [tuple(w) for w in ev["wins"]]
    lo, hi = min(a for a, _ in wins), max(b for _, b in wins)
    evs = input_events(keyrec.logs_since(inputrec.INPUTS, rec["started"] - 60), lo - 60, hi + 5)
    hs = R.holds([(t, k, c) for t, k, c in evs if k in ("b+", "b-")])
    rs = R.board(hs, R.rows(R.says(R.log_files(lo - 60), wins), hs, ev.get("guns_t") or []), wins)
    return rmboard.fill(rs, hs, wins), hs


def _correct(rec: dict) -> dict[str, int] | None:
    ev = rec.get("evidence") or {}
    if rec.get("drill") != "spray" or not (rg := ev.get("rungs")) or not ev.get("wins"):
        return None
    if (mkv := sessionvideo.find(rec, paths.videos_dir())) is None:
        return None
    had, after = ({g: rg[k][n] for g, n in R.GUNS} for k in ("before", "after"))
    rs, hs = _rows(rec)
    if R.walk([dict(r) for r in rs], had)["ladder"] != after:
        log.info("rmvideo: the logs no longer give the session's rungs; left as they are")
        return None
    n = fill(rs, hs, mkv)
    lg = R.walk(rs, had, length=(ev.get("log") or {}).get("length_from"))
    log.info("rmvideo: board read on %d sprays; rungs %s, without the video %s", n, lg["ladder"], after)
    from coach import practice
    d = practice._drill("spray")
    if lg["ladder"] == after or rmgun.load(d) != after:
        return None
    rmgun.save(d, {"log": lg})
    rmboard.write(rmspawn.cfg_dir(), lg["ladder"])  # his key's board follows
    ev["rungs"] = sprayholds.rungs(rs, had, lg)     # the review sees the corrected ones
    return lg["ladder"]


def correct(rec: dict) -> dict[str, int] | None:
    """A spray session's pointers after its video's boards: the new ones when they were moved.
    Never raises: the review comes after it."""
    try:
        return _correct(rec)
    except Exception:  # noqa: BLE001
        log.exception("rmvideo: the board of %s not read", rec.get("started"))
        return None
