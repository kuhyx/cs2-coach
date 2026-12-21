"""coach.dmlast: his last 5 first shots' moving share and the last one's way, for the strip over CS2."""
from __future__ import annotations

from coach import dmlast


def test_no_first_shot_yet() -> None:
    assert dmlast.last_shots([], {}, {}) is None and dmlast.say(None) is None


def test_share_over_the_last_five_and_the_last_shot() -> None:
    shots = [(1.0, "moving"), (2.0, "still"), (3.0, "moving"), (4.0, "still"), (5.0, "still"), (6.0, "moving")]
    got = dmlast.last_shots(shots, {6.0: "ws", 3.0: "ad"}, {})
    assert got == {"n": 5, "moving_pct": 40.0, "last": {"class": "moving", "key": "ws", "ms": None}}
    assert dmlast.say(got) == "Last 5: 40 % moving · last shot: ✗ moving W/S"


def test_every_way_a_last_shot_reads() -> None:
    def one(c, key=None, ms=None):
        return dmlast.say(dmlast.last_shots([(1.0, c)], {1.0: key} if key else {}, {1.0: ms} if ms is not None else {}))
    assert one("moving", "ad") == "Last 1: 100 % moving · last shot: ✗ moving A/D"
    assert one("moving") == "Last 1: 100 % moving · last shot: ✗ moving"
    assert one("still") == "Last 1: 0 % moving · last shot: ✓ standing still"
    assert one("counter", ms=83) == "Last 1: 0 % moving · last shot: ✓ counter-strafed 83 ms before"
    assert one("release", ms=120) == "Last 1: 0 % moving · last shot: ~ let go 120 ms before"
    assert one("release", ms=150) == "Last 1: 0 % moving · last shot: ✓ let go 150 ms before"
    assert one("release", ms=400) == "Last 1: 0 % moving · last shot: ✓ let go 400 ms before"
    assert one("release") == "Last 1: 0 % moving · last shot: ✗ let go"


def test_live_classifies_like_the_log(tmp_path) -> None:
    """The strip's Live and coach.inputs.analyze_log read the same keys the same way."""
    import gzip
    import random
    from coach import inputs
    rng = random.Random(7)
    ev, t = [], 1000
    for _ in range(4000):
        t += rng.choice([5, 20, 40, 70, 100, 150, 250, 400, 700])
        kind, code = rng.choice([("k+", "a"), ("k-", "a"), ("k+", "d"), ("k-", "d"), ("k+", "w"), ("k-", "w"), ("k+", "s"), ("k-", "s"),
                                 ("b+", "1"), ("b+", "1"), ("b-", "1"), ("k+", "space")])
        ev.append((t, kind, code))
    with gzip.open(tmp_path / "x.csv.gz", "wt") as f:
        f.write("# anchor unix=1000.0 xtime=0\n" + "".join(f"{t},{k},{c},,\n" for t, k, c in ev))
    shots: list = []
    inputs.analyze_log(tmp_path / "x.csv.gz", [(0, 1e9)], shots, dmlast.Live.SLIDE, skip=[])
    live, got = dmlast.Live(), []
    for e in ev:
        live.feed(*e)
    assert shots and [c for _, c in live.shots] == [c for _, c in shots]
    assert [round(1000 + t / 1000, 3) for t, _ in live.shots] == [round(u, 3) for u, _ in shots]


def test_live_counter_strafe() -> None:
    live = dmlast.Live()
    for e in [(1000, "k+", "a"), (1500, "k-", "a"), (1510, "k+", "d"), (1560, "k-", "d")]:
        assert live.feed(*e) is None
    assert live.feed(1600, "b+", "1") == "Last 1: 0 % moving · last shot: ✓ counter-strafed 40 ms before"
