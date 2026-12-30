#!/usr/bin/env python3
"""Keep CS2 smooth while tests and builds run: the game gets its own cores.

Runs as root (cs2-shield.service). Every 2 s it looks for a process named
``cs2``. While one runs:

* CS2 moves into its own systemd scope (``game.slice``) on the CPUs with the
  largest L3 cache (the 3D V-cache CCD on a 7900X3D: 0-5,12-17). Its memory is
  protected from reclaim (MemoryMin and MemoryLow, on game.slice too) and it gets a high CPU and IO weight.
* Every CS2 thread runs on the normal scheduler: a CS2 started from a
  SCHED_IDLE shell (Claude's tool shells are) inherits SCHED_IDLE and then
  waits whenever anything else wants its cores, which feels like mouse lag.
* The game CPUs use the ``performance`` energy preference (amd-pstate EPP):
  they clock up at once instead of ramping. The old value comes back after.
* ``user.slice`` (every other process of the desktop session, tests, builds,
  Claude, Steam, Discord) is limited to the remaining CPUs.

When CS2 exits, ``user.slice`` gets every CPU back. ``system.slice`` (Xorg,
which carries the mouse input) is never limited.

On a CPU with one L3 group there is nothing to split: CS2 still gets the
weights and the memory protection, and nothing else is limited.

Stdlib only: it runs on the system python as root.
"""

from __future__ import annotations

import logging
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

GAME_COMM = "cs2"
CLIP_MARK = b"cs2coachclip"  # coach.cs2procs: the POV clip recorder's headless CS2 stays idle
GAME_SLICE = "game.slice"
SCOPE_PREFIX = "cs2-game-"
OTHERS_SLICE = "user.slice"
MEMORY_LOW = 8 << 30  # CS2 uses 3-5 GB; protection covers only what it uses
MEMORY_MIN = 6 << 30  # never reclaimed: MemoryLow is only a wish once every other cgroup is squeezed
GAME_WEIGHT = 1000  # default is 100
POLL_SECONDS = 2.0

log = logging.getLogger("cs2-shield")


# ---------------------------------------------------------------- topology


def parse_cpu_list(text: str) -> list[int]:
    """'0-5,12-17' -> [0, 1, 2, 3, 4, 5, 12, ...]."""
    cpus: list[int] = []
    for part in text.strip().split(","):
        if not part:
            continue
        lo, _, hi = part.partition("-")
        cpus.extend(range(int(lo), int(hi or lo) + 1))
    return cpus


def format_cpu_list(cpus: list[int]) -> str:
    """[0, 1, 2, 5] -> '0-2,5'."""
    out: list[str] = []
    for cpu in sorted(set(cpus)):
        if out and out[-1][1] == cpu - 1:
            out[-1] = (out[-1][0], cpu)
        else:
            out.append((cpu, cpu))
    return ",".join(str(a) if a == b else f"{a}-{b}" for a, b in out)


def _size_bytes(text: str) -> int:
    text = text.strip()
    units = {"K": 1 << 10, "M": 1 << 20, "G": 1 << 30}
    if text and text[-1] in units:
        return int(text[:-1]) * units[text[-1]]
    return int(text or 0)


def l3_groups(sys_cpu: Path = Path("/sys/devices/system/cpu")) -> list[tuple[int, list[int]]]:
    """Distinct L3 caches as (size in bytes, cpus sharing it), online CPUs only."""
    groups: dict[tuple[int, ...], int] = {}
    for cpu_dir in sorted(sys_cpu.glob("cpu[0-9]*")):
        l3 = cpu_dir / "cache" / "index3"
        try:
            shared = tuple(parse_cpu_list((l3 / "shared_cpu_list").read_text()))
            size = _size_bytes((l3 / "size").read_text())
        except (OSError, ValueError):
            continue
        groups[shared] = size
    return sorted(((size, list(cpus)) for cpus, size in groups.items()), key=lambda g: g[1][0])


def split_cpus(groups: list[tuple[int, list[int]]]) -> tuple[list[int], list[int]]:
    """(game CPUs, other CPUs). The game takes the biggest L3 (first on a tie).

    One group (or none): nothing to split, both lists empty.
    """
    if len(groups) < 2:
        return [], []
    best = max(range(len(groups)), key=lambda i: (groups[i][0], -i))
    game = groups[best][1]
    others = [c for i, (_, cpus) in enumerate(groups) if i != best for c in cpus]
    return sorted(game), sorted(others)


def cpu_mask_bytes(cpus: list[int]) -> list[int]:
    """CPU set as systemd's AllowedCPUs byte array (bit n = CPU n)."""
    if not cpus:
        return []
    out = [0] * (max(cpus) // 8 + 1)
    for cpu in cpus:
        out[cpu // 8] |= 1 << (cpu % 8)
    return out


# ---------------------------------------------------------------- processes


def game_pids(proc: Path = Path("/proc"), comm: str = GAME_COMM) -> list[int]:
    """PIDs whose comm is exactly ``comm``, but not the coach's clip recorder (its command line
    has CLIP_MARK): it records at nice 19 and must not take his V-cache cores."""
    pids = []
    for entry in proc.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            if (entry / "comm").read_text().strip() == comm and CLIP_MARK not in (entry / "cmdline").read_bytes():
                pids.append(int(entry.name))
        except OSError:
            continue
    return sorted(pids)


def in_game_scope(pid: int, proc: Path = Path("/proc")) -> bool:
    try:
        return f"/{GAME_SLICE}/{SCOPE_PREFIX}" in (proc / str(pid) / "cgroup").read_text()
    except OSError:
        return False


LOW_POLICIES = (os.SCHED_IDLE, os.SCHED_BATCH)


def unidle(pid: int, proc: Path = Path("/proc"), get=os.sched_getscheduler,
           set_=os.sched_setscheduler) -> int:
    """Put every SCHED_IDLE/SCHED_BATCH thread of ``pid`` on SCHED_OTHER. Returns how many."""
    n = 0
    try:
        tids = [int(t.name) for t in (proc / str(pid) / "task").iterdir() if t.name.isdigit()]
    except OSError:
        return 0
    for tid in tids:
        try:
            if get(tid) in LOW_POLICIES:
                set_(tid, os.SCHED_OTHER, os.sched_param(0))
                n += 1
        except OSError:
            continue  # thread gone
    return n


EPP_FILE = "cpufreq/energy_performance_preference"


def set_epp(cpus: list[int], value: str | dict[int, str],
            sys_cpu: Path = Path("/sys/devices/system/cpu")) -> dict[int, str]:
    """Write the EPP of ``cpus`` (one value, or a saved per-CPU dict). Returns the old values
    of the CPUs it changed; CPUs without EPP (or with the performance governor) are skipped."""
    old: dict[int, str] = {}
    for cpu in cpus:
        f = sys_cpu / f"cpu{cpu}" / EPP_FILE
        want = value if isinstance(value, str) else value.get(cpu)
        try:
            cur = f.read_text().strip()
            if want and cur != want:
                f.write_text(want)
                old[cpu] = cur
        except OSError:
            continue
    return old


# ---------------------------------------------------------------- systemd


def run(cmd: list[str]) -> bool:
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        log.warning("%s: %s", " ".join(cmd[:4]), (res.stderr or res.stdout).strip())
    return res.returncode == 0


def scope_command(pid: int, game_cpus: list[int]) -> list[str]:
    """busctl call creating a transient scope that adopts the running ``pid``."""
    props: list[str] = ["PIDs", "au", "1", str(pid), "Slice", "s", GAME_SLICE,
                        "MemoryLow", "t", str(MEMORY_LOW),
                        "CPUWeight", "t", str(GAME_WEIGHT),
                        "IOWeight", "t", str(GAME_WEIGHT)]
    count = 5
    mask = cpu_mask_bytes(game_cpus)
    if mask:
        props += ["AllowedCPUs", "ay", str(len(mask)), *map(str, mask)]
        count += 1
    return ["busctl", "call", "org.freedesktop.systemd1", "/org/freedesktop/systemd1",
            "org.freedesktop.systemd1.Manager", "StartTransientUnit", "ssa(sv)a(sa(sv))",
            f"{SCOPE_PREFIX}{pid}.scope", "fail", str(count), *props, "0"]


def protect_memory() -> bool:
    """Memory protection on game.slice itself: a cgroup gets no more than its parent has, so the
    scope's MemoryLow did nothing under a slice at 0 (2026-12-30: 2.9 GB of CS2 in swap)."""
    return run(["systemctl", "set-property", "--runtime", GAME_SLICE,
                f"MemoryMin={MEMORY_MIN}", f"MemoryLow={MEMORY_LOW}"])


def limit_others(cpus: list[int]) -> bool:
    """AllowedCPUs on user.slice; an empty list gives every CPU back."""
    return run(["systemctl", "set-property", "--runtime", OTHERS_SLICE,
                f"AllowedCPUs={format_cpu_list(cpus)}"])


# ---------------------------------------------------------------- loop


class Shield:
    def __init__(self, game_cpus: list[int], other_cpus: list[int]) -> None:
        self.game_cpus = game_cpus
        self.other_cpus = other_cpus
        self.limited = False
        self.epp_saved: dict[int, str] = {}

    def tick(self, pids: list[int], shielded: set[int]) -> None:
        """One poll: ``pids`` running game processes, ``shielded`` those already moved."""
        for pid in pids:
            if pid not in shielded and run(scope_command(pid, self.game_cpus)):
                log.info("cs2 %d -> %s on CPUs %s", pid, GAME_SLICE,
                         format_cpu_list(self.game_cpus) or "all")
            fixed = unidle(pid)  # every poll: a thread can also start idle later
            if fixed:
                log.info("cs2 %d: %d thread(s) from SCHED_IDLE/BATCH to SCHED_OTHER", pid, fixed)
        if pids and not self.limited and self.other_cpus:
            if limit_others(self.other_cpus):
                self.limited = True
                log.info("%s limited to CPUs %s", OTHERS_SLICE, format_cpu_list(self.other_cpus))
        elif not pids and self.limited:
            self.release()
        if pids and not self.epp_saved:
            self.epp_saved = set_epp(self.game_cpus, "performance")
            if self.epp_saved:
                log.info("CPUs %s: energy preference performance", format_cpu_list(sorted(self.epp_saved)))
        elif not pids and self.epp_saved:
            self.restore_epp()

    def restore_epp(self) -> None:
        set_epp(sorted(self.epp_saved), self.epp_saved)
        log.info("CPUs %s: energy preference back", format_cpu_list(sorted(self.epp_saved)))
        self.epp_saved = {}

    def release(self) -> None:
        if limit_others([]):
            self.limited = False
            log.info("%s has every CPU again", OTHERS_SLICE)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
    game, others = split_cpus(l3_groups())
    log.info("game CPUs %s, others %s", format_cpu_list(game) or "all",
             format_cpu_list(others) or "unlimited")
    protect_memory()
    shield = Shield(game, others)
    # A crash or restart while CS2 ran must not leave user.slice limited.
    shield.limited = bool(others)
    shield.release()

    def stop(*_: object) -> None:
        if shield.limited:
            shield.release()
        if shield.epp_saved:
            shield.restore_epp()
        sys.exit(0)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    while True:
        pids = game_pids()
        shield.tick(pids, {p for p in pids if in_game_scope(p)})
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    if os.geteuid() != 0:
        sys.exit("cs2-shield must run as root (it moves CS2 between cgroups)")
    sys.exit(main())
