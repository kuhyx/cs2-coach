"""Queue Valve's Deathmatch for him: Start in the app, and CS2 is searching before he could
reach the mouse (kuhy, 2026-12-17: "just make the deathmatch drill work"; "make all of that
instant, it NEEDS to be faster than user otherwise what is the point of automation").

CS2 has no console command for matchmaking, and the console key never reaches the main menu,
so the coach clicks the menu itself: PLAY, MATCHMAKING, DEATHMATCH, GO. There are no fixed
waits. It reads a few screen pixels (python-xlib, about 0.25 ms per read) every POLL s and
clicks the moment the menu shows each step:

  GO not green          PLAY again (at most every PLAY_EVERY s: CS2 still loading, or the
                        play menu not open yet)
  GO green              MATCHMAKING and DEATHMATCH, then GO once the DEATHMATCH tab is lit
  GO red, after our GO  CANCEL SEARCH: it is queued, done (CS2's loading screen can be red
                        there too: red before the coach pressed GO is not a search)

Never while he is on a map (kuhy, 2026-12-21: "cs2-coach is hijacking my mouse while I am in
deathmatch": a queue left running clicked PLAY into his live game every 0.5 s, moving his mouse
and shooting): before every click drive() asks `in_map` (a GSI sample from after the queue began
shows a map, coach.dmqueue.on_map) and, if so, ends as "in_map" with no click.

Nor does a Start while he is already in a Deathmatch queue or disconnect (kuhy, 2026-12-21: "yes I
want the change"; a new DM session 5 s after the last one was dropped sent `disconnect` to his
live match): coach.launch asks in_dm() first, the last GSI post (note(), written by every post,
session or not) being fresh and in mode deathmatch on a map, and the new session just starts on
the game he is in.

Points are fractions of the CS2 window, measured on his 3840x2160 (Panorama scales with the
height, so any 16:9 size has them at the same place). Another aspect ratio: not tried, the app
says to queue by hand (coach.dmhint.QUEUE). The state goes to data/dmqueue.json for the
app's and the lock's hint, with the process's pid, start and a time it renews every BEAT_S: a queue
that died with the desktop leaves "trying" (also when the X server drops it) and is started again
(coach.dmrequeue).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path

from coach import cs2ctl, dmstripstart
from coach.paths import ROOT

STATE = ROOT / "data" / "dmqueue.json"
PLAY = (0.5156, 0.0315)
MATCHMAKING = (0.4271, 0.0815)
DEATHMATCH = (0.5156, 0.1231)
DM_ROW = (0.492, 0.539, 0.1231)  # across the DEATHMATCH label: its letters turn blue when picked
GO = (0.8776, 0.9556)
GO_STRIP = (0.807, 0.948, 0.9556)  # x from, x to, y: the button's body, left and right of its text
POLL = 0.02
PLAY_EVERY = 0.5
GO_WAIT = 1.0
SAME_S = 30.0
TIMEOUT = 180.0  # CS2 from cold takes ~50 s to its menu
BEAT_S = 3.0  # a running queue renews its time in STATE this often

LAST = ROOT / "data" / "last_gsi.json"  # the newest GSI post (note()), with or without a session
SAMPLES = ROOT / "data" / "active_samples.jsonl"  # coach.practice's GSI samples of the session
GSI_FRESH = 25.0  # s: GSI heartbeats every 10 s, an older sample says nothing (practice.GSI_ALIVE)

Grab = Callable[[int, int], tuple[int, int, int]]   # screen x, y -> r, g, b
Click = Callable[[int, int], None]


def color(rgbs: list[tuple[int, int, int]]) -> str:
    """'green' (GO), 'red' (CANCEL SEARCH), 'blue' (a lit tab) or 'other', from the mean."""
    n = len(rgbs) or 1
    r, g, b = (sum(c[i] for c in rgbs) / n for i in range(3))
    if g > 50 and g > 1.8 * r and g > 1.8 * b:
        return "green"
    if r > 70 and r > 2 * g and r > 2 * b:
        return "red"
    if b > 150 and b > r + 40:
        return "blue"
    return "other"


def at(geo: tuple[int, int, int, int], p: tuple[float, float]) -> tuple[int, int]:
    """Screen point of fraction p in the window geometry (x, y, w, h)."""
    x, y, w, h = geo
    return x + round(p[0] * w), y + round(p[1] * h)


def go_color(geo: tuple[int, int, int, int], grab: Grab) -> str:
    x0, x1, fy = GO_STRIP
    pts = [(x0 + (x1 - x0) * i / 7, fy) for i in (0, 1, 6, 7)]  # off the GO / CANCEL text
    return color([grab(*at(geo, p)) for p in pts])


def lit(geo: tuple[int, int, int, int], grab: Grab) -> bool:
    """The DEATHMATCH tab is the picked one: a letter of its label is blue (others are white)."""
    x0, x1, fy = DM_ROW
    return any(color([grab(*at(geo, (x0 + (x1 - x0) * i / 24, fy)))]) == "blue" for i in range(25))


def note(smp: dict) -> None:
    """Keep the newest GSI post's map, mode and time for in_dm() (every post, session or not), and his
    gun and health for the strip's speed replay (coach.dmlast.Live.context), whether the post is his own, and his
    rounds and kills (coach.dmlate), and his deaths and the game's phase (coach.dmslump)."""
    try:
        LAST.parent.mkdir(exist_ok=True)
        tmp = LAST.with_suffix(".tmp")
        tmp.write_text(json.dumps({k: smp.get(k) for k in ("t", "map", "mode", "phase", "gun", "hp", "me", "ammo", "kills", "deaths")}))
        tmp.replace(LAST)
    except OSError:
        pass  # a missed note only means a queue where none was needed


def gun_hp(path=None) -> tuple[str | None, int | None]:
    """His gun and health in the newest GSI post ((None, None) without one); health 0 in another
    player's post: he is dead, watching his killer (coach.dmdead)."""
    try:
        smp = json.loads((path or LAST).read_text())
        return smp.get("gun"), 0 if smp.get("me") is False else smp.get("hp")
    except (OSError, ValueError, AttributeError):
        return None, None


def in_dm(path=None, wall: Callable[[], float] = time.time) -> bool:
    """He is in a Deathmatch now: the last GSI post is fresh, on a map, in mode deathmatch."""
    try:
        smp = json.loads((path or LAST).read_text())
        return bool(smp.get("map")) and smp.get("mode") == "deathmatch" and wall() - smp["t"] <= GSI_FRESH
    except (OSError, ValueError, KeyError, TypeError):
        return False


def on_map(since: float, path=None, wall: Callable[[], float] = time.time) -> bool:
    """He is on a map right now: the newest GSI sample is fresh, named a map, and came after
    `since` (wall time: a map he is leaving on purpose, before our disconnect, does not count)."""
    try:
        last = (path or SAMPLES).read_text().rstrip().rsplit("\n", 1)[-1]
        smp = json.loads(last)
        return bool(smp.get("map")) and smp["t"] >= since and wall() - smp["t"] <= GSI_FRESH
    except (OSError, ValueError, KeyError, TypeError):
        return False


def drive(geo: Callable[[], tuple[int, int, int, int] | None], grab: Grab, click: Click,
          now: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep,
          timeout: float = TIMEOUT, in_map: Callable[[], bool] = lambda: False) -> str:
    """Click CS2's menu into a Deathmatch search. 'queued', 'in_map' (he is on a map: no click),
    'aspect' (never 16:9) or 'timeout'."""
    end, last_play, pressed, odd = now() + timeout, -1e9, None, False
    while now() < end:
        if in_map():
            return "in_map"
        g = geo()
        if g is None:  # no CS2 window yet
            sleep(POLL)
            continue
        odd = abs(g[2] / g[3] - 16 / 9) > 0.02  # CS2's start-up window is not 16:9 for a moment
        if odd:
            sleep(POLL)
            continue
        c = go_color(g, grab)
        if c == "red" and pressed is not None:
            return "queued"
        if c == "green":
            if pressed is not None and now() - pressed < GO_WAIT:
                pass  # GO stays green for a moment after the click: no tab clicks into the search
            elif not lit(g, grab):
                click(*at(g, MATCHMAKING))
                click(*at(g, DEATHMATCH))
            else:
                click(*at(g, GO))
                pressed = now()
        elif now() - last_play >= PLAY_EVERY:
            click(*at(g, PLAY))
            last_play = now()
        sleep(POLL)
    return "aspect" if odd else "timeout"


def born(pid: int) -> int | None:
    """When process `pid` started (ticks since boot, /proc/PID/stat): a reused pid has another.
    None: no such process, or one that ended and is not reaped (the queue is the coach's child)."""
    try:
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    except (FileNotFoundError, ProcessLookupError):
        return None
    return None if fields[0] in ("Z", "X") else int(fields[19])


def saved() -> dict:
    """STATE as written, {} without one."""
    try:
        s = json.loads(STATE.read_text())
    except (OSError, ValueError):
        return {}
    return s if isinstance(s, dict) else {}


def _save(state: str, started: float) -> None:
    STATE.parent.mkdir(exist_ok=True)
    pid = os.getpid()
    tmp = STATE.with_suffix(f".{pid}.tmp")
    tmp.write_text(json.dumps({"state": state, "started": started, "t": time.time(), "pid": pid, "born": born(pid)}))
    tmp.replace(STATE)


def guard(started: float, since: float, now: Callable[[], float] = time.monotonic) -> Callable[[], bool]:
    """drive()'s in_map: on_map(since), and every BEAT_S the "trying" state written again while it
    is still this process's (a newer queue has taken it over otherwise)."""
    beat = now()

    def check() -> bool:
        nonlocal beat
        if now() - beat >= BEAT_S:
            beat = now()
            s = saved()
            if (s.get("pid"), s.get("started")) == (os.getpid(), started):
                try:
                    _save("trying", started)
                except OSError:
                    pass  # a missed beat must not end the queue
        return on_map(since)

    return check


def state(started: float) -> str | None:
    """The queue state for a session started at `started`: 'trying', 'queued', 'in_map', 'aspect',
    'timeout', 'error' or None. coach.launch starts the queue just before the session is
    written, so it is the one launched in the SAME_S before it."""
    try:
        s = json.loads(STATE.read_text())
    except (OSError, json.JSONDecodeError):
        return None
    return s.get("state") if 0 <= started - s.get("started", -1e18) <= SAME_S else None


def _x() -> tuple[Callable[[], tuple[int, int, int, int] | None], Grab, Click]:  # pragma: no cover - his X desktop
    from Xlib import X, display
    from Xlib.ext import xtest
    os.environ.setdefault("DISPLAY", ":0")
    d = display.Display()
    root = d.screen().root
    active = d.intern_atom("_NET_ACTIVE_WINDOW")
    seen: list[int] = []

    def geo() -> tuple[int, int, int, int] | None:
        """CS2's window while it is the focused one, else None: no click lands in his browser.
        Brought forward once (i3 may have it on its own workspace); if he leaves it, it waits."""
        if not seen:
            if (w := cs2ctl.cs2_window()) is None:  # shown: the game window, not a hidden helper
                if (h := cs2ctl.cs2_window(visible=False)) is not None:  # on a workspace not shown
                    subprocess.run(["xdotool", "windowactivate", h], check=False, capture_output=True, timeout=5)
                return None
            subprocess.run(["xdotool", "windowactivate", w], check=False, capture_output=True, timeout=5)
            seen.append(int(w))
        prop = root.get_full_property(active, X.AnyPropertyType)
        if not prop or prop.value[0] != seen[0]:
            return None
        win = d.create_resource_object("window", seen[0])
        g = win.get_geometry()
        pos = win.translate_coords(root, 0, 0)
        return -pos.x, -pos.y, g.width, g.height

    def grab(x: int, y: int) -> tuple[int, int, int]:
        b = root.get_image(x, y, 1, 1, X.ZPixmap, 0xFFFFFFFF).data  # BGRA
        return b[2], b[1], b[0]

    def click(x: int, y: int) -> None:
        root.warp_pointer(x, y)
        for ev in (X.ButtonPress, X.ButtonRelease):
            xtest.fake_input(d, ev, 1)
        d.sync()

    return geo, grab, click


def run(started: float, disconnect: bool, again: bool = False) -> str:
    """The thread's body: leave a map CS2 is on (the key works in game), then queue. `again`
    (coach.dmrequeue): no click once any map of the session showed, and the display's
    variables read anew (an X restart changes the cookie the coach started with)."""
    _save("trying", started)
    try:
        if again:
            os.environ.update(dmstripstart.display())
        if disconnect:
            cs2ctl.switch_map("disconnect")
        geo, grab, click = _x()
        how = drive(geo, grab, click, in_map=guard(started, started if again else time.time()))
    except Exception as e:  # noqa: BLE001 - X gone, xdotool missing: he queues by hand
        if type(e).__name__ == "ConnectionClosedError":
            return "error"  # the X server dropped us: left "trying" for coach.dmrequeue
        how = "error"
    _save(how, started)
    return how


def start(started: float, disconnect: bool, again: bool = False) -> threading.Thread | None:
    """Queue in a scope of its own: CS2 from cold takes ~50 s to its menu, and a coach restart
    for new code (run.sh, mid-drill too) killed a queue thread in it, the state left "trying"
    (kuhy, 2026-12-17: "resilient to being rebuilt even in the middle of a drill"). A thread
    only without systemd-run."""
    if shutil.which("systemd-run"):
        _spawn([*cs2ctl.OWN_SCOPE, sys.executable, "-m", "coach.dmqueue", repr(started),
                *(["--disconnect"] if disconnect else []), *(["--again"] if again else [])])
        return None
    args = (started, disconnect, again) if again else (started, disconnect)
    t = threading.Thread(target=run, args=args, daemon=True, name="dmqueue")
    t.start()
    return t


def _spawn(cmd: list[str]) -> None:
    subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def main(argv: list[str]) -> str:
    """`python -m coach.dmqueue STARTED [--disconnect|--again]`: the queue of start(), detached."""
    if not argv or argv[1:] not in ([], ["--disconnect"], ["--again"]):
        raise SystemExit("usage: python -m coach.dmqueue STARTED [--disconnect|--again]")
    if argv[1:] == ["--again"]:
        return run(float(argv[0]), False, True)
    return run(float(argv[0]), argv[1:] == ["--disconnect"])


if __name__ == "__main__":  # pragma: no cover - the detached process
    main(sys.argv[1:])
