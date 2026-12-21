"""His keys and mouse buttons the moment they happen (kuhy, 2026-12-21: "it should appear within
100 ms of me shooting"): the strip over CS2 cannot wait for coach.inputrec's gzip log (flushed every
5 s) or a 2 s poll. Passive like the recorder: XInput2 raw events, game keys by name, others "other"."""
from __future__ import annotations

import struct
from collections.abc import Callable, Iterator

from Xlib import display
from Xlib.ext import ge, xinput

from coach.inputrec import GAME_KEYS, KEYSYM_NAMES, RAW_BUTTON_PRESS, RAW_BUTTON_RELEASE, RAW_KEY_PRESS, RAW_KEY_RELEASE
from Xlib import XK

MASK = xinput.RawKeyPressMask | xinput.RawKeyReleaseMask | xinput.RawButtonPressMask | xinput.RawButtonReleaseMask


def stream(d: display.Display | None = None, stop: Callable[[], bool] = lambda: False) -> Iterator[tuple[int, str, str]]:
    """(X time ms, "k+" / "k-" / "b+" / "b-", key name or button number), as they come."""
    d = d or display.Display()
    d.screen().root.xinput_select_events([(xinput.AllMasterDevices, MASK)])
    d.sync()
    names: dict[int, str] = {}

    def keyname(code: int) -> str:
        if code not in names:
            sym = d.keycode_to_keysym(code, 0)
            s = KEYSYM_NAMES.get(sym) or XK.keysym_to_string(sym) or ""
            names[code] = s if s in GAME_KEYS else "other"
        return names[code]

    while not stop():
        ev = d.next_event()
        if ev.type != ge.GenericEventCode:
            continue
        _dev, t, detail, _src, _vlen = struct.unpack_from("<HIIHH", bytes(ev.data), 0)
        if ev.evtype in (RAW_KEY_PRESS, RAW_KEY_RELEASE):
            yield t, "k+" if ev.evtype == RAW_KEY_PRESS else "k-", keyname(detail)
        elif ev.evtype in (RAW_BUTTON_PRESS, RAW_BUTTON_RELEASE) and detail not in (4, 5, 6, 7):
            yield t, "b+" if ev.evtype == RAW_BUTTON_PRESS else "b-", str(detail)
