"""A review's death stills: while he is still alive, and half of them from his longest run without a kill
(review 1798462069: both its death stills showed only the red or black view after the death, neither
where the enemy nor where the crosshair was).

GSI posts a death up to 3.5 s after it, so no fixed lead fits: of 433 deaths in 7 sessions, 0.3 s before
the post was already the view after the death in 217 and 1.5 s before it in 50, while in half of them the post
is under 0.4 s late and 1.5 s is too early for the enemy. living() finds that view in the video instead
(428 of 433). It starts as a pink wash over his body from behind, goes red and sometimes black: start()
reads VIEW_S before the post to AFTER_S past it at FPS, the middle of the picture (no HUD), and takes the
last stretch that is pink (over PINK; alive he stays under it, also hurt or at a sand wall) or black. The
still is LEAD_S before it (at 0.2 s his gun is often gone already), and its moment "u" is the death itself, for
the keys and the shot. No such view, or nothing else (his dark desktop): the still stays where the post puts it.

run() marks the most deaths in a row with no kill between them (the first such run of two or more),
and first() gives them half of the death stills, rounded up; the rest go over the other deaths. Not
all of them: his runs are 3 to 11 deaths, a review has 2 to 5 death stills.
"""
from __future__ import annotations

import subprocess
from collections import Counter
from pathlib import Path
from typing import Callable

LEAD_S = 0.4        # the still, before the view after the death starts
VIEW_S = 4.0        # that view is looked for from this long before the GSI post
AFTER_S = 0.5       # to this long after it
FPS = 10
SHORT = 3           # looks: a pink stretch under this is a flash, not a death
PINK = 0.06         # (R + B - 2 G) / (R + G + B) of the picture's middle
BLACK = 36          # R + G + B under this, of 765
SIZE = (16, 9)      # the middle, scaled down to this


def _dead(px: bytes) -> bool:
    """Whether these rgb pixels are the view after his death."""
    r, g, b = (sum(px[c::3]) * 3 / len(px) for c in range(3))
    return r + g + b < BLACK or (r + b - 2 * g) / (r + g + b) > PINK


def onset(looks: list[bool]) -> int | None:
    """The first look of the last stretch of SHORT or more dead ones; None without one, or when it is
    there from the first look on."""
    end = len(looks)
    for k in range(end - 1, -1, -1):
        if not looks[k]:
            end = k
        elif end - k >= SHORT and not (k and looks[k - 1]):
            return k or None
    return None


def start(mkv: Path, post: float) -> float | None:
    """When the view after the death posted at `post` starts, both in the video's seconds; None if not seen."""
    lo, n = max(0.0, post - VIEW_S), SIZE[0] * SIZE[1] * 3
    try:  # -ss before -i, as reviewframes.grab
        px = subprocess.run(["nice", "-n", "19", "ffmpeg", "-loglevel", "error", "-ss", f"{lo:.2f}", "-i", str(mkv),
                             "-t", f"{post + AFTER_S - lo:.2f}", "-an", "-vf",
                             f"fps={FPS},crop=iw*3/4:ih/2,scale={SIZE[0]}:{SIZE[1]}:flags=area",
                             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, timeout=60, check=False).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    k = onset([_dead(px[i:i + n]) for i in range(0, len(px) - n + 1, n)])
    return None if k is None else lo + k / FPS


def living(mkv: Path, m: dict) -> dict:
    """The picked moment m; a death's with its still while he is alive and its "u" at the death (see the module)."""
    if m.get("kind") != "death":
        return m
    post = m["t"] + m["lead"]
    dead = start(mkv, post)
    if dead is None:
        return m
    return m | {"t": round(max(0.0, dead - LEAD_S), 2), "u": m["u"] - (post - dead), "at": f"{LEAD_S:g} s before {m['at']}"}


def run(evs: list[dict], kills: list | None) -> list[dict]:
    """The moments with the deaths of his longest run without a kill marked "run" (see the module)."""
    after = {e["u"]: sum(k <= e["u"] for k in kills) for e in evs if e.get("kind") == "death"} if kills is not None else {}
    most, n = max(Counter(after.values()).items(), key=lambda c: (c[1], -c[0]), default=(0, 0))
    if n < 2:
        return evs
    mark = f" (one of {n} in a row without a kill)"
    return [e | {"run": True, "at": e["at"] + mark} if e.get("kind") == "death" and after[e["u"]] == most else e for e in evs]


def first(cand: list[dict], k: int, thin: Callable[[list[dict], int], list[dict]]) -> list[dict]:
    """At most k of these deaths, half of them from the run; `thin` spreads each part."""
    ran, rest = [m for m in cand if m.get("run")], [m for m in cand if not m.get("run")]
    n = max(min(len(ran), (k + 1) // 2), k - len(rest))
    return thin(ran, n) + thin(rest, k - min(n, len(ran)))
