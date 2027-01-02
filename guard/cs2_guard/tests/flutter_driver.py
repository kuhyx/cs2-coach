# Copyright (c) 2027 Krzysztof Rudnicki. MIT License.
"""The gate with its real windows in Flutter, in a throwaway X display.

Run by ``test_flutter_xvfb.py``. Arguments: a folder, the built program, a
scene: "whole" (a refused start, a session, the quota met) or "dies" (the
program is killed while it locks, and Tk goes on). The player is a mouse that
finds a button by reading the screen, so a word nobody can read fails as well.
Only the coach, the ledger and the CS2 window are made up.
"""

from __future__ import annotations

import csv
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
from typing import TYPE_CHECKING, Any

from gatelock import held_grabs

from cs2_guard import _coach, _flutter, _focus, _gate, _lock, _strip
from cs2_guard._verdict import Verdict

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

HERE, PROGRAM, SCENE = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
OWED = Verdict("2026-12-16", locked=True, reason="minutes owed", minutes=5, quota=40)
MET = Verdict("2026-12-16", locked=False, reason="quota met", minutes=40, quota=40)
PLAN: dict[str, object] = {"week": {"name": "Recoil"}, "items": [
    {"drill": "strafe", "name": "Strafe", "minutes": 10},
    {"drill": "spray", "name": "Spray", "minutes": 20},
]}
events: list[str] = []
refuse = [True]
session: list[dict[str, Any] | None] = [None]
today = [OWED]


def tool(*command: str) -> str:
    return subprocess.run(command, capture_output=True, text=True, check=True).stdout


def read(
    picture: Path, left: int = 0, top: int = 0, size: str = ""
) -> Iterator[tuple[str, int, int]]:
    """The words on the dark screen, or on the light button of ``size``."""
    change = ["-crop", size, "+repage", "-shave", "3x3", "-resize", "300%"]
    if not size:
        change = ["-resize", "300%", "-negate", "-threshold", "50%"]
    tool("magick", str(picture), "-colorspace", "Gray", *change, str(HERE / "part.png"))
    said = tool("tesseract", str(HERE / "part.png"), "-", "--psm", "6" if size else "11", "tsv")
    for row in csv.DictReader(io.StringIO(said), delimiter="\t", quoting=csv.QUOTE_NONE):
        if (row["text"] or "").strip():
            x, y, w, h = (int(row[k]) for k in ("left", "top", "width", "height"))
            yield row["text"].strip(), left + (x + w // 2) // 3, top + (y + h // 2) // 3


def words() -> list[tuple[str, int, int]]:
    """What the screen says, with the middle of each word."""
    picture = HERE / "screen.png"
    tool("import", "-window", "root", "-depth", "8", str(picture))
    found = list(read(picture))
    # The reader skips dark words on a light button, so it gets each by itself.
    told = tool(
        "magick", str(picture), "-colorspace", "Gray", "-threshold", "50%",
        "-define", "connected-components:verbose=true",
        "-define", "connected-components:area-threshold=600",
        "-connected-components", "8", "null:",
    )
    for size, w, h, left, top, color in re.findall(
        r"((\d+)x(\d+)\+(\d+)\+(\d+)) \S+ \S+ gray\((\d+)\)", told
    ):
        if color == "255" and int(w) < 400 and 20 < int(h) < 100:
            found += read(picture, int(left) + 3, int(top) + 3, size)
    return found


def see(word: str, *, seconds: float = 30) -> tuple[int, int]:
    """Where ``word`` is, once it is on the screen."""
    limit = time.monotonic() + seconds
    found: list[tuple[str, int, int]] = []
    while time.monotonic() < limit:
        found = words()
        for text, x, y in found:
            if word in re.split(r"[^\w]+", text):
                return x, y
        time.sleep(0.2)
    (HERE / "screen.png").rename(HERE / f"no-{word}.png")
    msg = f"no {word!r} on the screen: {' '.join(w for w, _, _ in found)}"
    raise AssertionError(msg)


def click(word: str) -> None:
    x, y = see(word)
    tool("xdotool", "mousemove", str(x), str(y), "click", "1")


def wait_for(what: Callable[[], object], name: str, *, seconds: float = 20) -> None:
    limit = time.monotonic() + seconds
    while not what():
        if time.monotonic() > limit:
            raise AssertionError(name)
        time.sleep(0.1)
    events.append(name)


def play() -> None:
    """What kuhy does in front of the screen."""
    see("Recoil")
    wait_for(held_grabs, "the lock holds the keyboard")
    if SCENE == "dies":
        tool("pkill", "-9", "-P", str(os.getpid()), "-x", PROGRAM.name)
        wait_for(lambda: _flutter.WINDOWS.broken, "the window died")
        see("Spray")
        wait_for(held_grabs, "Tk holds the keyboard")
        today[0] = MET
        return
    click("Strafe")
    see("Drill")
    events.append("the coach said no")
    refuse[0] = False
    click("Strafe")
    wait_for(lambda: session[0], "the session runs")
    wait_for(lambda: not held_grabs(), "the keyboard is free")
    see("Loading")
    events.append("the strip is up")
    session[0] = {"drill": "strafe", "stage": "run", "evidence": {"cs2": True, "on_map": True}}
    wait_for(lambda: not any(w == "Recoil" or "CS2" in w for w, _, _ in words()), "it hides in the game")
    session[0] = None
    see("Recoil")
    wait_for(held_grabs, "the lock is back")
    today[0] = MET


def player() -> None:
    try:
        play()
    except BaseException as exc:
        # The windows close with the process.
        print(events, repr(exc), file=sys.stderr, flush=True)
        os._exit(1)


def start(drill: str) -> dict[str, object]:
    if refuse[0]:
        raise _coach.Refused("drill")
    session[0] = {"drill": drill, "stage": "run", "evidence": {"cs2": True}}
    return {}


def main() -> None:
    _flutter.PROGRAM = PROGRAM  # type: ignore[misc]
    _lock.LEDGER = HERE / "ledger.json"  # type: ignore[misc]
    _lock.POLL_INTERVAL_MS = 1000  # type: ignore[misc]
    _strip.PLAY_POLL_S = 0.3  # type: ignore[misc]
    for module in (_gate, _lock, _strip):
        module.decide = lambda **_k: today[0]  # type: ignore[attr-defined]
    _gate.gate_hold = lambda **_k: None  # type: ignore[assignment]
    _coach.today = lambda: PLAN  # type: ignore[assignment]
    _coach.start = start  # type: ignore[assignment]
    _coach.live = lambda: session[0]  # type: ignore[assignment]
    _focus.cs2_focused = lambda: True  # type: ignore[assignment]
    _focus.cs2_rect = lambda: None  # type: ignore[assignment]
    if SCENE == "whole":
        _gate.Cs2Lock = None  # type: ignore[assignment, misc]
        _strip._hold_tk = None  # type: ignore[assignment]
    threading.Thread(target=player, daemon=True).start()
    events.append(f"exit {_gate.run_gate(production=True)}")
    events.append(f"grabs left {bool(held_grabs())}")
    print(json.dumps(events))


if __name__ == "__main__":
    main()
