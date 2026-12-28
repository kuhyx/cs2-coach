"""The bot e2e's test servers in memory (coach.testserver): each unit's MemoryHigh, where its swap fits, and what it
really took."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from coach import peekserver, testserver

MEMHIGH = "100M"          # a test unit's MemoryHigh (kuhy, 2026-12-18: "make the peaks 10x smaller"); CS2COACH_TEST_MEMHIGH
SWAP_NEED = 900 << 20     # bytes of swap a server held to MEMHIGH takes (797 MB measured 2026-12-28, nades)
CGROUPS = Path("/sys/fs/cgroup")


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


def swap_fits(slot: testserver.Slot, root: Path = CGROUPS) -> bool:
    """Whether the swap a capped server needs is there: a slice over the unit may have a limit for all in it. The
    board's (todoimpl-side.slice, 2 GB) holds two: with 9 up on 2026-12-28 it was full, nothing was left to swap out,
    and the kernel put each one over its MemoryHigh to sleep: 13 s of CPU in 11 min, then the engine's watchdog
    killed it. Counted by slot (the lower ones are capped first), as servers ready at once all still see it empty;
    and by what is free now, for what else runs in the slice."""
    out = subprocess.run(["systemctl", "--user", "show", slot.unit, "-p", "ControlGroup", "--value"],
                         check=False, capture_output=True, text=True).stdout.strip()
    for d in (root / out.lstrip("/")).parents:
        try:
            limit, used = (d / "memory.swap.max").read_text().strip(), int((d / "memory.swap.current").read_text())
        except OSError:   # the cgroups' root and above it
            continue
        if limit != "max" and (int(limit) < (slot.n + 1) * SWAP_NEED or int(limit) - used < SWAP_NEED):
            return False
    return True


def capped_ready(slot: testserver.Slot, drill: str, sid: str, *a, live=None, **kw) -> bool:
    """peekserver.wait_ready, then the unit's MemoryHigh (kuhy, 2026-12-18: "make it fast even under
    heavy load"): capped from the start, the boot's ~1 GB of allocations were throttled into swap, 11-14 s
    against 5-8 s without (one slot, load 11), so it boots free and only the rest of the run is held
    near memhigh(); its RAM peak is the boot's few seconds. Not where its swap has no room (swap_fits): it
    would stand still, at the same RAM."""
    ok = (live or peekserver.wait_ready)(drill, sid, *a, **kw)
    high = memhigh()
    if ok and high and swap_fits(slot):
        subprocess.run(["systemctl", "--user", "set-property", "--runtime", slot.unit, f"MemoryHigh={high}"],
                       check=False, capture_output=True, timeout=60)
    return ok


def footprint(slot: testserver.Slot) -> str:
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


def stopper(slot: testserver.Slot, stop=None, say=print):
    """peekserver.stop that first says the slot's footprint (the unit's counters go with it)."""
    stop = stop or peekserver.stop

    def stop_and_say(force: bool = False) -> None:
        if (force or peekserver.MARK.exists()) and (line := footprint(slot)):
            say(line)
        stop(force=force)
    return stop_and_say
