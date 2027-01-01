"""coach.dmlast: his last 5 first shots' moving share and the last one's way, for the strip over CS2."""
from __future__ import annotations

from coach import dmlast


def test_no_first_shot_yet() -> None:
    assert dmlast.last_shots([], {}, {}) is None and dmlast.say(None) is None and dmlast.detail(None) is None


def test_share_over_the_last_five_and_the_last_shot() -> None:
    shots = [(1.0, "moving"), (2.0, "still"), (3.0, "moving"), (4.0, "still"), (5.0, "still"), (6.0, "moving")]
    got = dmlast.last_shots(shots, {6.0: "ws", 3.0: "ad"}, {})
    assert got == {"n": 5, "moving_pct": 40.0, "last": {"class": "moving", "key": "ws", "ms": None, "speed": None, "how": None}}
    assert dmlast.say(got) == "moving, 2/5"
    assert dmlast.detail(got) == "Last 5: 40 % moving · last shot: ✗ moving W/S"


def test_every_way_a_last_shot_reads() -> None:
    def one(c, key=None, ms=None):
        return dmlast.detail(dmlast.last_shots([(1.0, c)], {1.0: key} if key else {}, {1.0: ms} if ms is not None else {}))
    assert one("moving", "ad") == "Last 1: 100 % moving · last shot: ✗ moving A/D"
    assert one("moving") == "Last 1: 100 % moving · last shot: ✗ moving"
    assert one("still") == "Last 1: 0 % moving · last shot: ✓ standing still"
    assert one("counter", ms=83) == "Last 1: 0 % moving · last shot: ✓ counter-strafed 83 ms before"
    assert one("release", ms=120) == "Last 1: 0 % moving · last shot: ✗ let go 120 ms before"
    assert one("release") == "Last 1: 0 % moving · last shot: ✗ let go"
    got = dmlast.last_shots([(1.0, "release")], {}, {1.0: 120})
    assert dmlast.detail(got, "hs") == "Last 1: 0 % moving · last shot: ✓ let go 120 ms before"
    got = dmlast.last_shots([(1.0, "moving")], {1.0: "ad"}, {}, {1.0: 112})
    assert dmlast.detail(got) == "Last 1: 100 % moving · last shot: ✗ moving A/D · 112 u/s"


def test_the_strip_text_is_short() -> None:
    """The strip: the speed, one word and the moving count only (idea 1797840757-2); the key, stop and ms are detail()'s."""
    assert dmlast.say(dmlast.last_shots([(1.0, "moving")], {1.0: "ad"}, {}, {1.0: 107})) == "107 moving, 1/1"
    shots = [(1.0, "moving"), (2.0, "moving"), (3.0, "still"), (4.0, "still"), (5.0, "counter")]
    assert dmlast.say(dmlast.last_shots(shots, {}, {5.0: 83}, {5.0: 9})) == "9 counter, 2/5"
    shots = [(1.0, "moving"), (2.0, "still"), (3.0, "still"), (4.0, "still"), (5.0, "release")]
    assert dmlast.say(dmlast.last_shots(shots, {}, {5.0: 64}, {5.0: 71})) == "71 let go, 1/5"  # the score drops it: red
    assert dmlast.say(dmlast.last_shots([(1.0, "release")], {}, {1.0: 120}), "hs") == "stopped, 0/1"  # "hs" counts it
    assert dmlast.say(dmlast.last_shots([(1.0, "release")], {}, {1.0: 120}), None) == "let go, 0/1"
    assert dmlast.say(dmlast.last_shots([(1.0, "still")], {}, {}, {1.0: 0})) == "0 still, 0/1"  # standing, not the drilled stop


def test_live_classifies_like_the_log(tmp_path, monkeypatch) -> None:
    """The strip's Live and coach.inputs.analyze_log name how he stood from the same keys the same way
    (the replayed speed forced to 0 in both: a held run key is then "still", a counter key still down "counter")."""
    import gzip
    import random
    from coach import inputs, movesim
    monkeypatch.setattr(movesim.Speed, "speed", lambda self, t: 0.0)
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
    inputs.analyze_log(tmp_path / "x.csv.gz", [(0, 1e9)], shots, None, skip=[])
    live = dmlast.Live()
    for e in ev:
        live.feed(*e)
    assert shots and [c for _, c in live.shots] == ["still" if c == "moving" else c for _, c in shots]
    assert [round(1000 + t / 1000, 3) for t, _ in live.shots] == [round(u, 3) for u, _ in shots]


def test_live_counter_strafe() -> None:
    live = dmlast.Live()
    for e in [(1000, "k+", "a"), (1500, "k-", "a"), (1510, "k+", "d"), (1640, "k-", "d")]:
        assert live.feed(*e) is None
    assert live.feed(1660, "b+", "1") == "9 counter, 0/1"
    assert dmlast.detail(live.last) == "Last 1: 0 % moving · last shot: ✓ counter-strafed 20 ms before · 9 u/s"
    live = dmlast.Live()  # the same tap only 50 ms long: still too fast to have stopped him
    for e in [(1000, "k+", "a"), (1500, "k-", "a"), (1510, "k+", "d"), (1560, "k-", "d")]:
        live.feed(*e)
    assert " early, " in live.feed(1600, "b+", "1")  # "moving" by speed, but he was stopping
    assert dmlast.detail(live.last).startswith("Last 1: 100 % moving · last shot: ✗ moving A/D")


def test_live_names_moving_by_the_speed_not_the_held_key() -> None:
    def shot(events, at):
        live = dmlast.Live()
        for e in events:
            live.feed(*e)
        live.feed(at, "b+", "1")
        return live.shots[0][1], live.speed[at], live.moved.get(at)
    assert shot([(1000, "k+", "d")], 1030) == ("still", 23, None)  # a key just pressed: no speed yet
    assert shot([(1000, "k+", "d")], 2500) == ("moving", 215, "ad")  # held 1.5 s: at top speed
    assert shot([(1000, "k+", "w"), (2000, "k-", "w")], 2020)[0] == "moving"  # let go 20 ms ago: still sliding
    assert shot([(1000, "k+", "w"), (2000, "k-", "w")], 2300)[0] == "release"  # let go 300 ms ago: stopped by now
    live = dmlast.Live()
    for e in [(1000, "k+", "w"), (2000, "k-", "w")]:
        live.feed(*e)
    assert live.feed(2250, "b+", "1").endswith(" let go, 0/1")  # a let-go stop "tap" drops
    live = dmlast.Live()
    live.rule = "hs"
    for e in [(1000, "k+", "w"), (2000, "k-", "w")]:
        live.feed(*e)
    assert live.feed(2250, "b+", "1").endswith(" stopped, 0/1")
    assert shot([(1000, "k+", "a"), (2000, "k-", "a")], 2020)[2] == "ad"
    assert shot([(1000, "k+", "space"), (1100, "k+", "w")], 1200)[0] == "still"  # in the air a key barely moves him


def test_replay_gives_the_unix_time_and_class() -> None:
    ev = [(100.0, "k+", "a"), (102.0, "b+", "1"), (102.1, "b-", "1"), (105.0, "b+", "1")]
    assert dmlast.replay(ev) == [(102.0, "moving"), (105.0, "moving")]
    assert dmlast.replay([]) == []


def test_context_the_guns_top_speed_and_death() -> None:
    live = dmlast.Live()
    live.context("weapon_awp", 100)
    assert live.sim.top == 200
    live.context("weapon_ak47", 100)
    live.feed(1000, "k+", "w")
    assert live.feed(2500, "b+", "1").endswith(" moving, 1/1")
    live.context(None, 100)
    assert live.sim.top == dmlast.TOP
    live.feed(2900, "b-", "1")
    live.context("weapon_ak47", 0)  # dead: no speed though the key is held, and his click is no first shot
    assert live.sim.speed(3600) == 0
    assert live.feed(3600, "b+", "1") is None and len(live.shots) == 1
    assert dmlast.detail(live.last) == "Last 1: 100 % moving · last shot: ✗ moving W/S · 215 u/s"


def test_slid_is_what_the_tap_score_drops() -> None:
    from coach import dmopen
    assert "release" in dmopen.LOST and dmlast.slid("release", "tap") and not dmlast.slid("release", "hs")


def test_a_medi_shot_knife_or_grenade_click_is_no_shot() -> None:
    for gun in ("weapon_healthshot", "weapon_knife_t", "weapon_bayonet", "weapon_hegrenade", "weapon_flashbang",
                "weapon_molotov", "weapon_decoy", "weapon_c4"):
        live = dmlast.Live()
        live.context(gun, 100)
        live.feed(1000, "k+", "w")
        assert live.feed(2500, "b+", "1") is None and live.shots == [] and live.last is None, gun
        live.context("weapon_ak47", 100)  # the AK is out: that click hid nothing, this one is his first shot
        assert live.feed(2600, "b+", "1").endswith(" moving, 1/1")
    for gun in ("weapon_taser", "weapon_glock"):
        live = dmlast.Live()
        live.context(gun, 100)
        live.feed(1000, "k+", "w")
        assert live.feed(2500, "b+", "1").endswith(" moving, 1/1"), gun


def test_the_console_says_how_long_after_key_up_an_early_click_came() -> None:
    last = {"n": 5, "moving_pct": 20.0, "last": {"class": "moving", "key": "ad", "ms": 55, "speed": 126, "how": "release"}}
    assert dmlast.detail(last) == "Last 5: 20 % moving · last shot: ✗ moving A/D, clicked 55 ms after letting go · 126 u/s"
    tapped = last | {"last": last["last"] | {"how": "counter"}}
    assert "clicked 55 ms after a tap" in dmlast.detail(tapped)
    old = last | {"last": last["last"] | {"how": None}}
    assert "clicked 55 ms after key up" in dmlast.detail(old)  # no name kept
    assert dmlast.say(last) == dmlast.say(tapped) == "126 early, 1/5"
    assert dmlast.say(old) == "126 moving, 1/5"
    held = last | {"last": last["last"] | {"ms": None, "how": "moving"}}
    assert dmlast.say(held) == "126 moving, 1/5"  # a key still held
    assert dmlast.detail(held) == "Last 5: 20 % moving · last shot: ✗ moving A/D · 126 u/s"


def test_an_early_click_out_of_a_step_from_standing() -> None:
    def play(*keys, click: int) -> tuple[dmlast.Live, str]:
        live = dmlast.Live()
        for t, kind, code in keys:
            live.feed(t, kind, code)
        live.feed(click, "b+", "1")
        return live, dmlast.detail(live.last) or ""

    step = ((5000, "k+", "a"), (5140, "k-", "a"))
    live, said = play(*step, click=5160)
    assert live.steps == {5160: 160} and "clicked 20 ms after letting go, a step from standing 160 ms before (number 1)" in said
    assert dmlast.say(live.last) == dmlast.say({k: v for k, v in live.last.items() if k != "steps"})  # the strip's is as it was
    # a key repeat is no new press
    assert play((5000, "k+", "a"), (5100, "k+", "a"), (5140, "k-", "a"), click=5160)[0].steps == {5160: 160}
    # the press 200 ms back or more: a run
    assert play((5000, "k+", "a"), (5190, "k-", "a"), click=5200)[0].steps == {}
    # another move key down as it began: no step from standing
    assert play((4000, "k+", "w"), (5000, "k+", "a"), (5140, "k-", "a"), (5150, "k-", "w"), click=5160)[0].steps == {}
    # a counter-tap just after letting go begins with nothing down too, and is none
    live, said = play((4000, "k+", "a"), (5000, "k-", "a"), (5030, "k+", "d"), (5060, "k-", "d"), click=5070)
    assert live.shots[-1][1] == "moving" and live.steps == {} and "step" not in said
