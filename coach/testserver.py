"""The bot e2e's own drill server, next to the live one (kuhy, 2026-12-17: "set it up so we
don't need to wait for the current session to end to run improvements").

tools/peekserver/e2e.py used to share the live server (cs2-server/): its session files, its
plugins (a test build hot-reloaded into his drill), its port and its unit. So it waited
for his session to end. It now plays on cs2-server-test/, a copy of the live tree:

    files of 1 MiB or more   hard links (the .vpk and .so files: 67 GB, no space, no time)
    the rest, and addons/    real copies (~300 MB: configs, Metamod, CounterStrikeSharp,
                             the plugins), so nothing the server writes reaches the live tree
    left out                 the drills' data folders, demos and logs (his, not the test's)

with its own port (PORT, GOTV TV_PORT) and unit (UNIT). The test's plugin build goes into
this tree only (install.sh with CS2COACH_SERVER_TREE=test), so his game never sees code
before it passed. sync() makes the copy again when the live server, Metamod or
CounterStrikeSharp changed (STAMP); the update unit waits for both servers (pgrep).

Side by side (kuhy, 2026-12-18: "make it be able to take any number of e2e runs in parallel"):
count() test servers (as many as ideas are worked on at once, coach.lanes.count(): kuhy, 2026-12-18: "as many
ideas in parallel as were most requested in one implement note"; CS2COACH_TEST_SLOTS overrides), each a
Slot with its own tree, ports, unit, lock and plugin build. Slot 0 keeps the names from before the slots (cs2-server-test/,
27125, e2e-test.lock), so an e2e from older code shares slot 0 only; slot n is
cs2-server-test<n>/ on ports PORT/TV_PORT + n * SLOT_STEP. claimed() gives an e2e the first
free slot, or waits for one. A copy is about 300 MB (the rest is hard links); a running one wants 0.9-1.0 GB of
anonymous memory, whatever the launch options, map or .NET settings (measured 2026-12-18), which MEMHIGH holds to
about 100 MB in RAM: the rest goes to swap (zram here), so footprint() tells RAM and swap apart.
Ports: the game's are 27125, 27135, ... and GOTV's 27030, 27040, ...: never each other's (they end in 5 and
0), never the live server's 27115 and 27020 or Steam's 27031-27037, for any slot number.
"""
from __future__ import annotations

import fcntl
import functools
import os
import shutil
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from coach import lanes, peekserver, serverdrills, steamlink

TREE = "cs2-server-test"
INSTALL_TREE = "test"     # install.sh CS2COACH_SERVER_TREE: the plugins go to cs2-server-test/
PORT = 27125
TV_PORT = 27030
UNIT = "cs2-coach-peekserver-test.service"
STAMP = ".mirror"         # in the copy: what it was made from
LINK_MIN = 1 << 20        # bytes: bigger files are hard links
SLOT_STEP = 10            # slot n's game and GOTV ports: PORT and TV_PORT + n * this
MEMHIGH = "100M"          # a test unit's MemoryHigh (kuhy, 2026-12-18: "make the peaks 10x smaller"); CS2COACH_TEST_MEMHIGH


def count() -> int:
    """The test servers: CS2COACH_TEST_SLOTS, else the ideas worked on at once (lanes.count())."""
    try:
        return max(1, int(os.environ["CS2COACH_TEST_SLOTS"]))
    except (KeyError, ValueError):
        return lanes.count()


@dataclass(frozen=True)
class Slot:
    """One test server (module doc). Its name is install.sh's CS2COACH_SERVER_TREE."""
    n: int = 0

    @property
    def name(self) -> str:
        return INSTALL_TREE + (str(self.n) if self.n else "")

    @property
    def tree(self) -> str:
        return f"cs2-server-{self.name}"

    @property
    def port(self) -> int:
        return PORT + self.n * SLOT_STEP

    @property
    def tv_port(self) -> int:
        return TV_PORT + self.n * SLOT_STEP

    @property
    def unit(self) -> str:
        return f"cs2-coach-peekserver-{self.name}.service"

    @property
    def lock(self) -> str:
        return f"e2e-{self.name}.lock"


FIRST = Slot()


def live() -> Path:
    return serverdrills.server_home() / serverdrills.TREE


def root(slot: Slot = FIRST) -> Path:
    return serverdrills.server_home() / slot.tree


def stamp(src: Path | None = None) -> str:
    """The live server's build (twice once its files are Steam's), Metamod and CounterStrikeSharp: the copy
    is current while this matches. The plugins are not in it: the test builds its own."""
    src = src or live()
    versions = serverdrills.server_home() / "versions"
    parts = [peekserver.buildid(src / "steamapps" / "appmanifest_730.acf") or "-", *steamlink.mark(src)[:1]]
    for name in ("metamod", "css"):
        try:
            parts.append((versions / name).read_text().strip())
        except OSError:
            parts.append("-")
    return " ".join(parts)


def _data_dirs(src: Path) -> set[str]:
    """csgo/<plugin lowercased>/: each drill's session, results and clock (his)."""
    plugins = src / "game" / "csgo" / "addons" / "counterstrikesharp" / "plugins"
    return {p.name.lower() for p in plugins.iterdir() if p.is_dir()} if plugins.is_dir() else set()


def _skip(rel: Path, data: set[str]) -> bool:
    csgo = rel.parts[:2] == ("game", "csgo")
    if csgo and len(rel.parts) >= 3 and (rel.parts[2] in data or rel.parts[2] == "logs"):
        return True
    return rel.suffix in (".dem", ".log")


def _files(src: Path) -> Iterator[Path]:
    for d, dirs, files in os.walk(src):
        dirs.sort()
        for name in sorted(files) + [x for x in dirs if os.path.islink(os.path.join(d, x))]:
            yield Path(d, name).relative_to(src)


def copy(src: Path, dst: Path) -> None:
    """dst: src's tree, big files as hard links, the rest copied (module doc)."""
    data = _data_dirs(src)
    for rel in _files(src):
        if _skip(rel, data):
            continue
        s, t = src / rel, dst / rel
        t.parent.mkdir(parents=True, exist_ok=True)
        if s.is_symlink():
            t.symlink_to(os.readlink(s))
        elif s.stat().st_size >= LINK_MIN and "addons" not in rel.parts:
            os.link(s, t)
        else:
            shutil.copy2(s, t)


def current(dst: Path | None = None) -> bool:
    dst = dst or root()
    try:
        return (dst / STAMP).read_text() == stamp()
    except OSError:
        return False


def sync(say=print, slot: Slot = FIRST) -> bool:
    """Make the copy (again) if it is missing or older than the live server. False: no live
    server to copy (install.sh has not run)."""
    src, dst = live(), root(slot)
    if not (src / "game" / "bin").is_dir():
        say(f"no live server in {src}: run tools/peekserver/install.sh first")
        return False
    if current(dst):
        return True
    say(f"test server: copying {src} to {dst} (big files as hard links)")
    tmp = dst.with_name(dst.name + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    copy(src, tmp)
    (tmp / STAMP).write_text(stamp())
    shutil.rmtree(dst, ignore_errors=True)
    tmp.rename(dst)
    for f in (serverdrills.server_home() / "versions").glob(f"plugin-{slot.name}-*"):
        f.unlink()  # the copy brought the live plugins: build the test's own again
    return True


def build(cmd: list[str], plugin: str, live: bool = False, slot: Slot = FIRST) -> bool:
    """Build `plugin` and install it: into the slot's tree (install.sh --plugin with
    CS2COACH_SERVER_TREE), or with `live` into his server (a running drill reloads it), the
    DLL the slot's e2e ran (CS2COACH_TESTED_IN)."""
    env = os.environ | ({"CS2COACH_TESTED_IN": slot.name} if live else {"CS2COACH_SERVER_TREE": slot.name})
    return subprocess.run([*cmd, str(peekserver.INSTALL), "--plugin", plugin], check=False, env=env).returncode == 0


def running(slot: Slot = FIRST) -> bool:
    return peekserver._active(slot.unit)


LOCK = "e2e-test.lock"    # in server_home(): slot 0's; every e2e keeps it open (others())
E2E = "tools/peekserver/e2e.py"
WAIT_S = 1800.0           # a lockless e2e still running: wait at most this long


def _holds(pid: str, lock: Path) -> bool:
    """Process `pid` has `lock` open: an e2e with the lock, holding or waiting for it."""
    try:
        fds = list(Path(f"/proc/{pid}/fd").iterdir())
    except OSError:
        return False
    for fd in fds:
        try:
            if os.readlink(fd) == str(lock):
                return True
        except OSError:
            continue
    return False


def others() -> bool:
    """Another e2e process without the lock (from before it; this repo's or a worktree's)."""
    lock = serverdrills.server_home() / LOCK
    out = subprocess.run(["pgrep", "-f", E2E], check=False, capture_output=True, text=True).stdout
    return any(int(p) != os.getpid() and _python(p) and not _holds(p, lock) for p in out.split())


def _python(pid: str) -> bool:
    """The e2e itself (python's argv[1]), not a wrapper whose command line names it (uv run, timeout,
    a shell) nor a tools/ship.py whose -m does (2026-12-22: its nades e2e on slot 0 waited 30 min)."""
    try:
        return Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")[1].endswith(E2E.encode())
    except (OSError, IndexError):
        return False


def _free(first, held: list) -> Slot | None:
    """The first slot whose lock this e2e got (`first`: slot 0's lock file, already open)."""
    for n in range(count()):
        slot = Slot(n)
        f = first if n == 0 else (serverdrills.server_home() / slot.lock).open("a")
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            if n:
                f.close()
            continue
        if n:
            held.append(f)
        return slot
    return None


@contextmanager
def claimed(say=print, poll: float = 2.0, wait: float = WAIT_S) -> Iterator[Slot]:
    """A test server and its plugin build for this run alone (2026-12-18: a nades and a peeks
    e2e started on one together; one's start stopped the other's server mid-session): the first
    free slot's flock, or wait for one. Slot 0's lock file stays open the whole run, so
    others() knows this e2e. An e2e from before the lock does not take it and plays on slot
    0, so on slot 0 this also waits until no such e2e runs: its server stopped is not enough,
    its cleanup stops the test server once more (it killed a run that started in between)."""
    first = (serverdrills.server_home() / LOCK).open("a")
    held: list = []
    try:
        slot = _free(first, held)
        if slot is None:
            say(f"waiting: all {count()} test servers have an e2e")
            while (slot := _free(first, held)) is None:
                time.sleep(poll)
        end = time.time() + wait
        if slot.n == 0 and others():
            say("waiting: an e2e without the lock is running")
            while others() and time.time() < end:
                time.sleep(poll)
        say(f"test server {slot.n}: {slot.tree}, port {slot.port}")
        yield slot
    finally:
        for f in held:
            f.close()
        first.close()


def patches(slot: Slot = FIRST) -> list[tuple[object, str, object]]:
    """What the e2e swaps so the coach's server code drives the slot's test server; and the 6 s a
    player gets to read "all cleared" before the log, as no one reads it here (faster e2e); the test
    units' MemoryHigh, and the footprint said before each stop."""
    from coach import drillchat, practice
    return [(drillchat, "start_unit", lambda: True), (serverdrills, "TREE", slot.tree), (peekserver, "PORT", slot.port), (peekserver, "TV_PORT", slot.tv_port),
            (peekserver, "UNIT", slot.unit), (peekserver, "running", functools.partial(running, slot)),
            (practice, "CLEARED_GRACE", 0.5),
            (peekserver, "unit_command", functools.partial(unit_command, live=peekserver.unit_command, cap=False)),
            (peekserver, "wait_ready", functools.partial(capped_ready, slot, live=peekserver.wait_ready)),
            (peekserver, "stop", stopper(slot))]


def memhigh() -> str:
    """The test units' MemoryHigh: CS2COACH_TEST_MEMHIGH, else MEMHIGH; "" or "0" none (the old 1 GB peaks)."""
    v = os.environ.get("CS2COACH_TEST_MEMHIGH", MEMHIGH)
    return "" if v in ("", "0") else v


def unit_command(mp: str, idle: bool = False, live=None, cap: bool = True) -> list[str]:
    """The live systemd-run line (`live`, else peekserver's) plus the test unit's memory limit: past
    MemoryHigh the kernel reclaims (swaps out) instead of growing, so the unit's RAM peak stays near it.
    The e2e boots without it (cap False) and caps once ready (capped_ready)."""
    cmd = (live or peekserver.unit_command)(mp, idle)
    high = memhigh()
    if high and cap:
        cmd.insert(cmd.index("--collect"), f"--property=MemoryHigh={high}")
    return cmd


def capped_ready(slot: Slot, drill: str, sid: str, *a, live=None, **kw) -> bool:
    """peekserver.wait_ready, then the unit's MemoryHigh (kuhy, 2026-12-18: "make it fast even under
    heavy load"): capped from the start, the boot's ~1 GB of allocations were throttled into swap, 11-14 s
    against 5-8 s without (one slot, load 11), so it boots free and only the rest of the run is held
    near memhigh(); its RAM peak is the boot's few seconds."""
    ok = (live or peekserver.wait_ready)(drill, sid, *a, **kw)
    high = memhigh()
    if ok and high:
        subprocess.run(["systemctl", "--user", "set-property", "--runtime", slot.unit, f"MemoryHigh={high}"],
                       check=False, capture_output=True, timeout=60)
    return ok


def footprint(slot: Slot = FIRST) -> str:
    """What the slot's unit took, said honestly: systemd's MemoryPeak is RAM only and leaves out
    what went to swap, so the real footprint is the RAM now plus the swap now. "" if it is not running."""
    out = subprocess.run(["systemctl", "--user", "show", slot.unit, "-p", "MemoryCurrent", "-p", "MemoryPeak",
                          "-p", "MemorySwapCurrent", "-p", "MemorySwapPeak"], check=False, capture_output=True, text=True).stdout
    v = {k: int(x) for k, _, x in (line.partition("=") for line in out.split()) if x.isdigit()}
    if "MemoryCurrent" not in v:
        return ""
    mb = {k: round(x / 1048576) for k, x in v.items()}
    return (f"test server {slot.n} memory: RAM {mb['MemoryCurrent']} MB now, {mb.get('MemoryPeak', 0)} MB peak; "
            f"swap {mb.get('MemorySwapCurrent', 0)} MB now, {mb.get('MemorySwapPeak', 0)} MB peak; "
            f"real footprint {mb['MemoryCurrent'] + mb.get('MemorySwapCurrent', 0)} MB")


def stopper(slot: Slot, stop=None, say=print):
    """peekserver.stop that first says the slot's footprint (the unit's counters go with it)."""
    stop = stop or peekserver.stop

    def stop_and_say(force: bool = False) -> None:
        if (force or peekserver.MARK.exists()) and (line := footprint(slot)):
            say(line)
        stop(force=force)
    return stop_and_say
