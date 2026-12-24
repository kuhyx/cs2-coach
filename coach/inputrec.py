"""Record keyboard/mouse input (X11 XInput2 raw events) while CS2 is running.

Passive: reads the X server's raw event stream like a key-overlay app; it never touches
the CS2 process. Keys outside GAME_KEYS are written as "other", so chat text is not stored.

Output: inputs/<start>.csv.gz with rows  t_ms,kind,code,dx,dy
  kind: k+/k- key down/up, b+/b- mouse button down/up, m raw mouse motion (dx, dy in counts)
  t_ms: X server time (ms); line 1 is a comment "# anchor unix=<float> xtime=<int>" for syncing with demos.

Every 5 s it also writes its heartbeat, input or not (coach.heartbeat).

Usage: python -m coach.inputrec            (daemon: waits for cs2, records each session)
       python -m coach.inputrec --once     (record now until Ctrl+C, for testing)
"""
from __future__ import annotations

import argparse
import gzip
import signal
import struct
import sys
import time
from datetime import datetime
from pathlib import Path

from Xlib import XK, display
from Xlib.ext import ge, xinput

from coach import cs2procs, heartbeat
from coach.paths import ROOT

INPUTS = ROOT / "inputs"
RAW_KEY_PRESS, RAW_KEY_RELEASE, RAW_BUTTON_PRESS, RAW_BUTTON_RELEASE, RAW_MOTION = 13, 14, 15, 16, 17
GAME_KEYS = set("abcdefghijklmnopqrstuvwxyz0123456789") | {
    "space", "Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Tab", "Escape", "grave",
    "F1", "F2", "F3", "F4", "F5", "Caps_Lock",
}


KEYSYM_NAMES = {getattr(XK, n): n[3:] for n in dir(XK) if n.startswith("XK_") and n[3:] in GAME_KEYS}


def cs2_running() -> bool:
    """His CS2, not the POV clip recorder's headless one (its keys are not his)."""
    return bool(cs2procs.his())


def _fp3232(b: bytes, off: int) -> float:
    integral, frac = struct.unpack_from("<iI", b, off)
    return integral + frac / 2**32


def record(stop) -> Path | None:
    d = display.Display()
    root = d.screen().root
    mask = (xinput.RawKeyPressMask | xinput.RawKeyReleaseMask | xinput.RawButtonPressMask
            | xinput.RawButtonReleaseMask | xinput.RawMotionMask)
    root.xinput_select_events([(xinput.AllMasterDevices, mask)])
    d.sync()
    INPUTS.mkdir(exist_ok=True)
    path = INPUTS / (datetime.now().strftime("%Y-%m-%d_%H%M%S") + ".csv.gz")
    names: dict[int, str] = {}

    def keyname(code: int) -> str:
        if code not in names:
            sym = d.keycode_to_keysym(code, 0)
            s = KEYSYM_NAMES.get(sym) or XK.keysym_to_string(sym) or ""
            names[code] = s if s in GAME_KEYS else "other"
        return names[code]

    n, start, beaten = 0, time.time(), time.monotonic()
    heartbeat.beat(start, n, start)
    try:
        with gzip.open(path, "wt") as f:
            anchored = False
            last_check = time.monotonic()
            while not stop():
                if time.monotonic() - beaten >= heartbeat.BEAT_S:
                    beaten = time.monotonic()
                    heartbeat.beat(start, n, time.time())
                if not d.pending_events():
                    time.sleep(0.001)
                    if time.monotonic() - last_check > 5:
                        last_check = time.monotonic()
                        f.flush()
                    continue
                ev = d.next_event()
                if ev.type != ge.GenericEventCode:
                    continue
                b = bytes(ev.data)
                _dev, t, detail, _src, vlen = struct.unpack_from("<HIIHH", b, 0)
                if not anchored:
                    f.write(f"# anchor unix={time.time():.3f} xtime={t}\n")
                    anchored = True
                et = ev.evtype
                if et == RAW_MOTION:
                    vmask = int.from_bytes(b[22:22 + 4 * vlen], "little")
                    nvals = bin(vmask).count("1")
                    raw = 22 + 4 * vlen + 8 * nvals  # raw (unaccelerated) values follow the accelerated ones
                    vals = {}
                    for i, bit in enumerate(k for k in range(32) if vmask >> k & 1):
                        vals[bit] = _fp3232(b, raw + 8 * i)
                    f.write(f"{t},m,,{vals.get(0, 0):.2f},{vals.get(1, 0):.2f}\n")
                elif et in (RAW_KEY_PRESS, RAW_KEY_RELEASE):
                    f.write(f"{t},{'k+' if et == RAW_KEY_PRESS else 'k-'},{keyname(detail)},,\n")
                elif et in (RAW_BUTTON_PRESS, RAW_BUTTON_RELEASE) and detail not in (4, 5, 6, 7):
                    f.write(f"{t},{'b+' if et == RAW_BUTTON_PRESS else 'b-'},{detail},,\n")
                elif et == RAW_BUTTON_PRESS:  # scroll wheel (often bound to jump)
                    f.write(f"{t},b+,{detail},,\n")
                n += 1
    finally:  # a restart of the unit too (main's SIGTERM): the log closed whole, an empty one gone
        heartbeat.beat(start, n, time.time())
        if n == 0:
            path.unlink(missing_ok=True)
    return path if n else None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--seconds", type=float, default=0)
    a = ap.parse_args()
    if a.once:
        end = time.monotonic() + a.seconds if a.seconds else None
        print(record(lambda: end is not None and time.monotonic() > end))
        return
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    while True:  # daemon: one file per CS2 session
        while not cs2_running():
            time.sleep(5)
        last = [time.monotonic()]

        def stop() -> bool:
            if time.monotonic() - last[0] > 5:
                last[0] = time.monotonic()
                return not cs2_running()
            return False

        print("recorded", record(stop), flush=True)


if __name__ == "__main__":
    main()
