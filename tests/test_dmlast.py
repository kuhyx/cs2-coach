"""coach.dmlast: his last 5 first shots' moving share and the last one's way, for the strip over CS2."""
from __future__ import annotations

from coach import dmlast


def test_no_first_shot_yet() -> None:
    assert dmlast.last_shots([], {}, {}) is None and dmlast.say(None) is None


def test_share_over_the_last_five_and_the_last_shot() -> None:
    shots = [(1.0, "moving"), (2.0, "still"), (3.0, "moving"), (4.0, "still"), (5.0, "still"), (6.0, "moving")]
    got = dmlast.last_shots(shots, {6.0: "ws", 3.0: "ad"}, {})
    assert got == {"n": 5, "moving_pct": 40.0, "last": {"class": "moving", "key": "ws", "ms": None}}
    assert dmlast.say(got) == "Last 5: 40 % moving · last shot: moving W/S"


def test_every_way_a_last_shot_reads() -> None:
    def one(c, key=None, ms=None):
        return dmlast.say(dmlast.last_shots([(1.0, c)], {1.0: key} if key else {}, {1.0: ms} if ms is not None else {}))
    assert one("moving", "ad") == "Last 1: 100 % moving · last shot: moving A/D"
    assert one("moving") == "Last 1: 100 % moving · last shot: moving"
    assert one("still") == "Last 1: 0 % moving · last shot: standing still"
    assert one("counter", ms=83) == "Last 1: 0 % moving · last shot: counter-strafed 83 ms before"
    assert one("release", ms=120) == "Last 1: 0 % moving · last shot: let go 120 ms before"
    assert one("release") == "Last 1: 0 % moving · last shot: let go"
