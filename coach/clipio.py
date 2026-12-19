"""What coach.roundclips talks to the machine through (tests swap it for a fake one), and how it gives up."""
from __future__ import annotations

import os
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path


class Gone(Exception):
    """The clip instance died or never came up: no clip this time."""


class Yield(Gone):
    """His own CS2 started: kill ours, leave everything, try later."""


@dataclass
class Io:
    run: Callable = subprocess.run
    popen: Callable = subprocess.Popen
    now: Callable = time.monotonic
    sleep: Callable = time.sleep
    kill: Callable = os.kill
    killpg: Callable = os.killpg
    proc: Path = Path("/proc")
