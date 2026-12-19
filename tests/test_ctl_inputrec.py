"""coach.inputrec: XInput2 raw events -> input log, and the daemon loop.

The X display is a fake object (no connection to the real X server is ever made),
time is a fake clock and the log goes to a temp dir.
"""
from __future__ import annotations

import gzip
import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from Xlib import XK
from Xlib.ext import ge

from coach import inputrec as IR


class Clock:
    def __init__(self, step: float = 0.0) -> None:
        self.now, self.step = 0.0, step

    def monotonic(self) -> float:
        self.now += self.step
        return self.now

    def sleep(self, s: float) -> None:
        self.now += s

    def time(self) -> float:
        return 1_700_000_000.0


def raw(evtype: int, t: int, detail: int, vlen: int = 0, tail: bytes = b"") -> mock.Mock:
    data = struct.pack("<HIIHH", 2, t, detail, 3, vlen) + b"\0" * 8 + tail
    return mock.Mock(type=ge.GenericEventCode, evtype=evtype, data=data)


def motion(t: int, dx: tuple[int, int], dy: tuple[int, int]) -> mock.Mock:
    accel = struct.pack("<iIiI", 99, 0, 99, 0)  # accelerated values come first: ignored
    return raw(IR.RAW_MOTION, t, 0, 1, struct.pack("<I", 0b11) + accel + struct.pack("<iIiI", *dx, *dy))


class FakeDisplay:
    KEYS = {38: XK.XK_a, 36: XK.XK_Return, 9: XK.XK_Escape, 99: 0}

    def __init__(self, events: list) -> None:
        self.events = list(events)
        self.idle = True  # report "nothing pending" once first
        self.root = mock.Mock()
        self.lookups: list[int] = []

    def screen(self) -> mock.Mock:
        return mock.Mock(root=self.root)

    def sync(self) -> None:
        pass

    def keycode_to_keysym(self, code: int, _index: int) -> int:
        self.lookups.append(code)
        return self.KEYS[code]

    def pending_events(self) -> int:
        if self.idle:
            self.idle = False
            return 0
        return len(self.events)

    def next_event(self):
        return self.events.pop(0)

    def done(self) -> bool:
        return not self.idle and not self.events


class RecordTest(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp()) / "inputs"
        p = mock.patch.object(IR, "INPUTS", self.dir)
        p.start()
        self.addCleanup(p.stop)

    def record(self, events: list) -> tuple[Path | None, FakeDisplay]:
        disp = FakeDisplay(events)
        with mock.patch.object(IR.display, "Display", return_value=disp), \
                mock.patch.object(IR, "time", Clock(step=10)):
            return IR.record(disp.done), disp

    def test_writes_anchor_motion_keys_buttons_and_wheel(self) -> None:
        events = [
            mock.Mock(type=2),                         # a core event: not ours
            motion(1000, (3, 2**31), (-2, 0)),         # raw dx 3.5, dy -2
            raw(IR.RAW_KEY_PRESS, 1001, 38), raw(IR.RAW_KEY_RELEASE, 1002, 38),
            raw(IR.RAW_KEY_PRESS, 1003, 36), raw(IR.RAW_KEY_PRESS, 1004, 99),
            raw(IR.RAW_KEY_PRESS, 1005, 9),
            raw(IR.RAW_BUTTON_PRESS, 1006, 1), raw(IR.RAW_BUTTON_RELEASE, 1007, 1),
            raw(IR.RAW_BUTTON_PRESS, 1008, 4), raw(IR.RAW_BUTTON_RELEASE, 1009, 4),
        ]
        path, disp = self.record(events)
        self.assertEqual(path.parent, self.dir)
        with gzip.open(path, "rt") as fh:
            lines = fh.read().splitlines()
        self.assertEqual(lines[0], "# anchor unix=1700000000.000 xtime=1000")
        self.assertEqual(lines[1:], [
            "1000,m,,3.50,-2.00", "1001,k+,a,,", "1002,k-,a,,", "1003,k+,other,,", "1004,k+,other,,",
            "1005,k+,Escape,,", "1006,b+,1,,", "1007,b-,1,,", "1008,b+,4,,",
        ])
        self.assertEqual(disp.lookups, [38, 36, 99, 9])  # each keycode looked up once
        disp.root.xinput_select_events.assert_called_once()

    def test_nothing_recorded_leaves_no_file(self) -> None:
        self.assertEqual(self.record([mock.Mock(type=2)]), (None, mock.ANY))
        self.assertEqual(list(self.dir.iterdir()), [])

    def test_fp3232(self) -> None:
        self.assertEqual(IR._fp3232(struct.pack("<iI", -1, 2**30), 0), -0.75)

    def test_cs2_running(self) -> None:
        with mock.patch.object(IR.cs2procs, "his", return_value=["7"]):
            self.assertTrue(IR.cs2_running())
        with mock.patch.object(IR.cs2procs, "his", return_value=[]):  # only the clip recorder's CS2
            self.assertFalse(IR.cs2_running())


class Stop(Exception):
    pass


class MainTest(unittest.TestCase):
    def test_once_for_some_seconds(self) -> None:
        clock, seen = Clock(), []

        def record(stop):
            seen.append(stop())
            clock.now += 3
            seen.append(stop())
            return "file"
        with mock.patch.object(IR, "time", clock), mock.patch.object(IR, "record", record), \
                mock.patch("sys.argv", ["inputrec", "--once", "--seconds", "2"]), \
                mock.patch("builtins.print") as out:
            IR.main()
        self.assertEqual(seen, [False, True])
        out.assert_called_once_with("file")

    def test_once_until_interrupted(self) -> None:
        clock = Clock()

        def record(stop):
            clock.now += 1e6
            return stop()
        with mock.patch.object(IR, "time", clock), mock.patch.object(IR, "record", record), \
                mock.patch("sys.argv", ["inputrec", "--once"]), mock.patch("builtins.print") as out:
            IR.main()
        out.assert_called_once_with(False)

    def test_daemon_records_each_cs2_session(self) -> None:
        clock, seen = Clock(), []

        def record(stop):
            seen.append(stop())      # just started: no check
            clock.now += 6
            seen.append(stop())      # cs2 still up
            clock.now += 6
            seen.append(stop())      # cs2 gone
            return "session.csv.gz"
        running = mock.Mock(side_effect=[False, True, True, False, Stop])
        with mock.patch.object(IR, "time", clock), mock.patch.object(IR, "record", record), \
                mock.patch.object(IR, "cs2_running", running), mock.patch("sys.argv", ["inputrec"]), \
                mock.patch("builtins.print") as out, self.assertRaises(Stop):
            IR.main()
        self.assertEqual(seen, [False, False, True])
        out.assert_called_once_with("recorded", "session.csv.gz", flush=True)
        self.assertEqual(clock.now, 17)  # one 5 s wait for cs2, then the session


if __name__ == "__main__":
    unittest.main()
