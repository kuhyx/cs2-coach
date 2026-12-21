"""coach.inputlive: raw X events as (time, kind, key), at once."""
from __future__ import annotations

import struct
from unittest import mock

from Xlib import XK
from Xlib.ext import ge

from coach import inputlive as IL
from coach.inputrec import RAW_BUTTON_PRESS, RAW_BUTTON_RELEASE, RAW_KEY_PRESS, RAW_KEY_RELEASE, RAW_MOTION


def raw(evtype: int, t: int, detail: int) -> mock.Mock:
    return mock.Mock(type=ge.GenericEventCode, evtype=evtype, data=struct.pack("<HIIHH", 2, t, detail, 3, 0) + b"\0" * 8)


class Disp:
    KEYS = {38: XK.XK_a, 36: XK.XK_Return}

    def __init__(self, events: list) -> None:
        self.events, self.root, self.lookups = list(events), mock.Mock(), []

    def screen(self) -> mock.Mock:
        return mock.Mock(root=self.root)

    def sync(self) -> None:
        pass

    def keycode_to_keysym(self, code: int, _i: int) -> int:
        self.lookups.append(code)
        return self.KEYS[code]

    def next_event(self) -> mock.Mock:
        return self.events.pop(0)


def test_stream_names_keys_and_buttons() -> None:
    d = Disp([mock.Mock(type=2), raw(RAW_MOTION, 1, 0), raw(RAW_KEY_PRESS, 1001, 38), raw(RAW_KEY_RELEASE, 1002, 38),
              raw(RAW_KEY_PRESS, 1003, 36), raw(RAW_BUTTON_PRESS, 1004, 1), raw(RAW_BUTTON_RELEASE, 1005, 1),
              raw(RAW_BUTTON_PRESS, 1006, 4)])
    assert list(IL.stream(d, lambda: not d.events)) == [
        (1001, "k+", "a"), (1002, "k-", "a"), (1003, "k+", "other"), (1004, "b+", "1"), (1005, "b-", "1")]
    assert d.lookups == [38, 36]  # each keycode once
    d.root.xinput_select_events.assert_called_once()


def test_stream_opens_its_own_display() -> None:
    d = Disp([])
    with mock.patch.object(IL.display, "Display", return_value=d):
        assert list(IL.stream(stop=lambda: True)) == []
