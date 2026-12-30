"""coach.rmboard: one key on Recoil Master sets the board to the rung to do, and the line it leaves in CS2's log
puts the settings on the sprays (temp cfg folder and logs: conftest points the real ones away)."""
from __future__ import annotations

import gzip
import json
import re
import time
from pathlib import Path

import pytest

from coach import clipcfg, practice, rmactive, rmboard, rmgun, rmkeys, rmspawn, sprayholds
from coach import rmladder as R
from coach.paths import ROOT

D = {"id": "spray", "metric": "rungs_cleared", "launch": {"workshop": [{"id": 3100869952}]}}
T0 = time.mktime((2026, 12, 30, 19, 0, 0, 0, 0, -1))
WIN = [(T0, T0 + 600)]
M4S = {"m4a1": 18, "m4a1_silencer": 18}  # both through 50%: the AK's rungs are the ones to do
ROUND = 'World triggered "Round_Start"'


def at(dt: float, text: str) -> str:
    return time.strftime("L %m/%d/%Y - %H:%M:%S: ", time.localtime(T0 + dt)) + text


def press(dt: float, step: int) -> list[str]:
    """What END leaves in the log: the tag's reset, then the tag of the step's cfg."""
    tag = re.search(r"^alias cs2coach_rm_tag sv_tags (\S+)$", rmboard.cfg(step), re.M)[1]  # type: ignore[index]
    return [at(dt, 'server_cvar: "sv_tags" "0"'), at(dt, f'server_cvar: "sv_tags" "{tag}"')]


def said(dt: float, hit: int, fired: int, sess: str) -> str:
    return at(dt, f'"kuhy<0><[U:1:49383814]><CT>" say "| Hits/Fired: {hit}/{fired} (1%) | SESS: {sess} (1%)"')


@pytest.fixture
def log(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):  # noqa: ANN201
    def put(*lines: str) -> None:
        (tmp_path / "s.log").write_text("\n".join(lines) + "\n")
    monkeypatch.setattr(R, "log_files", lambda since: [tmp_path / "s.log"])
    return put


def spray(rel: float, hit: int = 30, fired: int = 30, off: int | None = None) -> tuple[dict, tuple[float, float]]:
    """A printed AK spray at 50% (its row, its mouse1 hold), released at rel; the map's line comes 0.5 s later."""
    n = 6.0 if fired >= R.TAP else 0.1
    return ({"t": float(int(T0 + rel + 0.5)), "gun": "ak47", "bt": 50 if fired >= R.TAP else None, "mode": None, "size": None,
             "impacts": None, "in": hit, "of": fired, "hold_s": n, "off": off, "clean": hit >= fired >= 30},
            (T0 + rel - n, T0 + rel))


def fill(*items: tuple[dict | None, tuple[float, float]]) -> list[dict]:
    return rmboard.fill([r for r, _ in items if r], [h for _, h in items], WIN)


def got(rs: list[dict]) -> list[tuple]:
    """(second, fired, mode, size, impacts) of each row."""
    return [(int(r["t"] - T0), r["of"], r["mode"], r["size"], r["impacts"]) for r in rs]


def test_the_key_reads_the_cfg_down_and_runs_it_up() -> None:
    assert rmboard.hook().splitlines()[:3] == ['alias +cs2coach_rm_board "exec cs2coach_board"',
                                               'alias -cs2coach_rm_board "cs2coach_rm_go"', 'bind "END" "+cs2coach_rm_board"']


def test_a_steps_cfg_sets_the_board_of_the_ladders_words() -> None:
    for i, words in enumerate(R.STEPS):
        mode, dot, imp = rmboard.STEPS[i]
        his = {1: 3, 3: 2, 2: 1}[mode]  # the button from the left -> the number in his rule
        assert words.startswith(f"mode {his}, dot {dot}") and imp == words.endswith("impacts on")
        c = rmboard.cfg(i)
        assert f"ghosthair_mode.{mode}_branch SetValueTest 1; " in c and f"ghosthair_size.{dot}_branch SetValueTest 1" in c
        assert f"pattern_settings.value SetValue {mode - 1}; ent_fire @rm.ghosthair.sizeset.value SetValue {dot - 1}" in c
        assert f"show_impacts_branch SetValueTest {imp}; ent_fire @servercommand Command cs2coach_rm_tag" in c
        ran = re.findall(r"cs2coach_rm_b\d", c.splitlines()[-1])
        assert c.splitlines()[-1].startswith("alias cs2coach_rm_go ") and ran == [f"cs2coach_rm_b{n}" for n in range(1, 5)]
        assert all(ln.startswith(("// ", "alias cs2coach_rm_")) and len(ln) < 200 for ln in c.splitlines())
        assert c.index(".*_branch SetValueTest 0") < c.index("SetValueTest 1")  # the old lights out first


def test_each_step_lights_the_button_that_shows_what_his_rule_says() -> None:
    """The board as the map builds it (recoil_master's entities): MODE buttons at x -368, -343, -318 set pattern
    0 FULL PATTERN, 1 SINGLE, 2 SINGLE + NEXT 2; SIZE 1-3 sit under them. Review 1798655993's still f08.jpg, the
    whole red path on screen: the first MODE button from the left and the third SIZE button lit."""
    shows = {1: "whole", 2: "single", 3: "next two"}
    assert [shows[m] for m, _, _ in rmboard.STEPS] == ["whole"] * 4 + ["next two", "single"]
    assert rmboard.STEPS[0][:2] == (1, 3)  # f08.jpg
    assert "pattern_settings.value SetValue 0; " in rmboard.cfg(0)


def test_write_follows_the_ladder(tmp_path: Path) -> None:
    f = tmp_path / rmboard.CFG
    rmboard.write(None, {"ak47": 2})
    rmboard.write(tmp_path / "no", {"ak47": 2})
    rmboard.write(tmp_path, None)
    rmboard.write(tmp_path, {g: 60 for g, _ in R.GUNS})  # all cleared
    assert not f.exists()
    rmboard.write(tmp_path, {"ak47": 2})
    assert f.read_text() == rmboard.cfg(2)
    was = f.stat().st_mtime_ns
    rmboard.write(tmp_path, {"ak47": 2, "m4a1": 5})
    assert f.stat().st_mtime_ns == was  # unchanged: not written again
    rmboard.write(tmp_path, {"ak47": 60, "m4a1": 5})  # the ladder's gun
    assert f.read_text() == rmboard.cfg(5)


def test_presses_in_time_order_a_line_in_two_files_once(tmp_path: Path) -> None:
    a, b = tmp_path / "x.log", tmp_path / "x_001.log"
    a.write_text("\n".join([*press(-5, 0), *press(10, 2), at(20, "junk sv_tags"), "sv_tags junk", *press(700, 1)]))
    b.write_text("\n".join([*press(10, 2), at(30, ROUND), at(40, 'server_cvar: "sv_tags" "mine"'), at(5, '"sv_tags" = ""')]))
    ps = rmboard.presses([a, b, tmp_path / "gone.log"], *WIN[0])
    assert [(t - T0, s) for t, s in ps] == [
        (5, None), (10, None), (10, {"mode": 1, "size": 2, "impacts": False}), (20, None), (30, None), (40, None)]
    assert rmboard.presses([], *WIN[0]) == []


def test_sprays_after_a_press_carry_its_settings(log) -> None:  # noqa: ANN001
    log(*press(20, 0), *press(60, 2))
    rs = fill(spray(15), spray(30), spray(33, 1, 1), spray(40, 28), spray(66.9), spray(80))
    assert got(rs) == [(15, 30, None, None, None),  # before the first press
                       (20, 0, 1, 3, True), (30, 30, 1, 3, True), (33, 1, 1, 3, True), (40, 30, 1, 3, True),
                       (60, 0, 1, 2, False), (67, 30, None, None, None),  # its hold began inside the press's second
                       (80, 30, 1, 2, False)]


@pytest.mark.parametrize("since", [
    [(None, (T0 + 25.0, T0 + 25.1))],  # a click the map did not print: a button
    [spray(25.1, 0, 1)],               # printed, without a hit
])
def test_a_shot_that_may_be_a_button_makes_them_unknown(log, since: list) -> None:  # noqa: ANN001
    log(*press(20, 0))
    assert got(fill(*since, spray(35), spray(45)))[-2:] == [(35, 30, None, None, None), (45, 30, None, None, None)]


def test_a_new_round_or_no_hold_makes_them_unknown(log) -> None:  # noqa: ANN001
    log(*press(20, 0), at(40, ROUND))
    lost = spray(55)[0] | {"hold_s": None}  # the key log missed its hold
    assert [x[2] for x in got(fill(spray(35), spray(50), (lost, (T0 + 300, T0 + 301))))] == [1, 1, None, None]


def test_other_compares_what_is_known() -> None:
    assert not rmboard.other({"of": 30}, 0) and not rmboard.other({"mode": None, "size": None, "impacts": None}, 0)
    on = {"mode": 1, "size": 3, "impacts": True}
    assert [rmboard.other(on, i) for i in range(6)] == [False, True, True, True, True, True]
    assert [rmboard.other({"mode": 1, "size": None, "impacts": None}, i) for i in range(6)] == [False] * 4 + [True] * 2


def test_a_press_arms_and_only_the_rungs_own_settings_clear_it(log) -> None:  # noqa: ANN001
    """AK 50%, 14 cleared: dot 2 is to do. He presses END again before the coach saw the clear: dot 2 stays."""
    log(*press(10, 2), *press(30, 2), *press(50, 3))
    rs = fill(spray(20), spray(40), spray(60))
    w = R.walk(rs, M4S | {"ak47": 14})
    assert (w["ladder"]["ak47"], w["taps"], w["best"]) == (16, 3, None)  # 20: dot 2; 40: dot 2 again, none; 60: dot 1
    assert [x["ladder"] for x in w["sprays"]] == [True] * 3  # still minutes on the ladder
    bare = [r | {"mode": None, "size": None, "impacts": None} for r in rs]
    assert R.walk(bare, {"ak47": 14})["ladder"]["ak47"] == 17  # unknown settings: one guessed too many


def test_a_press_is_one_change_beside_the_sess_counter(log) -> None:  # noqa: ANN001
    """END fires no bullet, so SESS (off) stays 0 on it, and a button he shoots shows in off alone."""
    log(*press(20, 2))
    w = R.walk(fill(spray(15), spray(30, off=0), spray(40, off=0)), {"ak47": 13})
    assert (w["taps"], w["ladder"]["ak47"]) == (1, 15)  # 15, then 30 on dot 2; 40 needs a change
    rs = fill(spray(15), spray(30, off=0), (None, (T0 + 32, T0 + 32.1)), spray(45, off=1))
    lg = R.walk(rs, {"ak47": 13})
    assert (lg["taps"], lg["ladder"]["ak47"]) == (2, 16)  # END, then a button
    assert sprayholds.rungs(rs, {"ak47": 13}, lg)["board_changes"] == {"AK-47 50%": 2}


def test_score_puts_them_on_the_sessions_sprays(log, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: ANN001
    monkeypatch.setattr(rmactive, "samples", lambda: [{"t": T0, "activity": "playing"}])
    rmgun.PTR.write_text(json.dumps({f"weapon_{g}": {"cleared": n} for g, n in (M4S | {"ak47": 14}).items()}))
    keys, rows = tmp_path / "in.csv.gz", [f"# anchor unix={T0:.3f} xtime=0"]
    for b in (30, 50):
        rows += [f"{(b - 6) * 1000},b+,1,,", f"{b * 1000},b-,1,,"]
    with gzip.open(keys, "wt") as f:
        f.write("\n".join(rows) + "\n")
    lines = [said(30, 30, 30, "30/30"), said(50, 29, 30, "59/60")]
    log(*lines)
    ev: dict = {"guns_t": [[T0, "weapon_ak47"]]}
    assert (R.score(D, [keys], WIN, ev), ev["log"]["taps"], ev["log"]["sprays"][0]["mode"]) == (51, 0, None)
    old = {k: ev[k] for k in ev if k != "log"}
    log(*press(10, 2), *lines)
    ev = {"guns_t": [[T0, "weapon_ak47"]]}
    assert (R.score(D, [keys], WIN, ev), ev["log"]["taps"]) == (51, 1)
    assert [(x["mode"], x["size"], x["impacts"], x["ladder"]) for x in ev["log"]["sprays"]] == [(1, 2, False, True)] * 2
    assert {k: ev[k] for k in ev if k != "log"} == old  # his minutes and the review's rungs: the same


def test_the_coach_writes_the_key_and_each_new_rung(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(rmspawn, "cfg_dir", lambda: tmp_path)
    monkeypatch.setattr(practice, "SAMPLES", tmp_path / "samples.jsonl")
    rmgun.PTR.write_text(json.dumps({f"weapon_{g}": {"cleared": n} for g, n in (M4S | {"ak47": 14}).items()}))
    f, a = tmp_path / rmboard.CFG, {"drill": "spray", "started": T0, "map": rmspawn.MAP}
    t = rmspawn.arm(D, "recoil_master").read_text()  # type: ignore[union-attr]
    assert rmboard.hook() in t and f.read_text() == rmboard.cfg(2)
    for ev in ({"on_map": True}, {"on_map": True, "log": {}}, {"on_map": False, "log": {"ladder": M4S | {"ak47": 15}}}):
        rmspawn.follow(a, ev)
        assert f.read_text() == rmboard.cfg(2)
    rmspawn.follow(a, {"on_map": True, "log": {"ladder": M4S | {"ak47": 15}}})
    assert f.read_text() == rmboard.cfg(3)


def test_no_other_bind_in_the_coach_takes_the_key() -> None:
    src = "".join(p.read_text() for p in (ROOT / "coach").glob("*.py") if p.name != "rmboard.py")
    bound = {k.upper() for k in re.findall(r'bind\s+\\?"?([A-Za-z0-9_]+)', src)} | set(clipcfg.BINDS) | set(rmkeys.KEYS)
    assert rmboard.KEY not in bound
