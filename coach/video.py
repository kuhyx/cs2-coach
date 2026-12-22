"""Match video: ▶ Premier match starts cs2-coach-video.service, the session's end stops it.

The unit runs scripts/record_match.sh (the game monitor DP-1, coach.recmonitor, 1080p30, <XDG videos>/cs2/).
"""
from __future__ import annotations

import subprocess

UNIT = "cs2-coach-video.service"


def _systemctl(verb: str) -> None:
    subprocess.Popen(["systemctl", "--user", verb, "--no-block", UNIT],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def start() -> None:
    _systemctl("start")


def stop() -> None:
    _systemctl("stop")


def restart() -> None:
    """A recorder whose file stopped growing (coach.dmvideo): stopped, and a new file started."""
    _systemctl("restart")
