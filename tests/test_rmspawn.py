"""coach.rmspawn: Recoil Master's user hook gives the ladder's rifle, the spot comes from his first
rifle spray, and each life away from it is put back on it once (no key reaches his CS2, no real
cfg folder: conftest; here a temp one)."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from unittest import mock

import pytest

from coach import cs2ctl, dmhint, gui_data, launch, practice, rmgun, rmspawn

PRESS = rmspawn._press  # the real one (conftest stubs it for every test)

CFG = rmspawn.cfg_dir  # the real one (conftest points it away)
A = {"drill": "spray", "started": 1000.0, "map": "recoil_master"}
ON = {"on_map": True}
D = {"id": "spray", "metric": "rungs_cleared", "launch": {"workshop": [{"id": 3100869952}]}}


def s(t: float, **kw: object) -> dict:
    return {"t": t, "map": "workshop/3100869952/recoil_master", "me": True, "activity": "playing", "hp": 100,
            "gun": "weapon_ak47", "ammo": 30, "pos": [0.0, 0.0, 0.0], "fwd": [1.0, 0.0, 0.0]} | kw


@pytest.fixture
def run(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict:
    """Samples to write, keys pressed, the plan's spray drill (its pointer: AK-47 cleared)."""
    box: dict = {"keys": [], "ok": True}
    monkeypatch.setattr(practice, "SAMPLES", tmp_path / "samples.jsonl")
    monkeypatch.setattr(rmspawn, "_press", lambda cmd: box["keys"].append(cmd) or box["ok"])
    monkeypatch.setattr(gui_data, "plan", lambda: {"drills": [{"id": "dm"}, D]})
    rmgun.PTR.write_text(json.dumps({"weapon_ak47": {"cleared": 60}}))
    box["put"] = lambda *ss: practice.SAMPLES.write_text("".join(json.dumps(x) + "\n" for x in ss))
    return box


def test_cfg_dir_is_his_cs2s() -> None:
    with mock.patch.object(cs2ctl, "cfg_dir", return_value=Path("/x/cfg")):
        assert CFG() == Path("/x/cfg")


def test_arm_writes_the_hook_with_the_ladder_gun(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    assert rmspawn.arm(D, "recoil_master") is None  # no CS2
    monkeypatch.setattr(rmspawn, "cfg_dir", lambda: tmp_path)
    assert rmspawn.arm(D, "aim_botz") is None  # another workshop map
    f = rmspawn.arm(D, "recoil_master")
    assert f == tmp_path / "recoil_master" / "userconfig.cfg"
    assert "mp_ct_default_primary weapon_ak47\nmp_t_default_primary weapon_ak47\n" in f.read_text()
    rmgun.PTR.write_text(json.dumps({"weapon_ak47": {"cleared": 60}}))
    assert "mp_t_default_primary weapon_m4a1\n" in rmspawn.arm(D, "recoil_master").read_text()  # type: ignore[union-attr]
    rmgun.PTR.write_text(json.dumps({f"weapon_{g}": {"cleared": 60} for g in ("ak47", "m4a1", "m4a1_silencer")}))
    assert rmspawn.gun(D) == "weapon_ak47"  # all cleared: the AK


def test_launch_target_arms_it(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(rmspawn, "cfg_dir", lambda: tmp_path)
    with mock.patch.object(launch.cs2ctl, "workshop_state", return_value={"subscribed": True, "map": "recoil_master"}):
        t = launch.target(D)
    assert t["cmd"] == "map_workshop 3100869952 recoil_master"
    assert (tmp_path / "recoil_master" / "userconfig.cfg").exists()


def test_spot_reads_only_a_whole_one() -> None:
    assert rmspawn.spot() is None
    rmspawn.SPOT.write_text("{bad")
    assert rmspawn.spot() is None
    rmspawn.SPOT.write_text(json.dumps({"pos": [1, 2], "fwd": [1, 0, 0]}))
    assert rmspawn.spot() is None
    rmspawn.SPOT.write_text(json.dumps({"pos": [1, 2, 3], "fwd": [1, 0, 0]}))
    assert rmspawn.spot() == {"pos": [1, 2, 3], "fwd": [1, 0, 0]}


def test_capture_is_the_first_rifle_spray() -> None:
    ss = [s(1, gun="weapon_deagle", ammo=7), s(2, gun="weapon_deagle", ammo=6),  # the corridor's Deagle
          s(3, ammo=30), s(4, gun="weapon_m4a1", ammo=29),  # a switch is no spray
          s(5, gun="weapon_m4a1", ammo=None), s(6, gun="weapon_m4a1", ammo=28),
          s(7, gun="weapon_m4a1", ammo=27, pos=None),
          s(8, gun="weapon_m4a1", ammo=26, pos=[5.0, 6.0, 7.0], fwd=[0.0, 1.0, 0.0])]
    assert rmspawn.capture(ss) == {"pos": [5.0, 6.0, 7.0], "fwd": [0.0, 1.0, 0.0], "gun": "weapon_m4a1", "t": 8}
    assert rmspawn.capture(ss[:3]) is None


def test_place_eye_and_angles_and_the_gun() -> None:
    sp = {"pos": [100.0, -20.0, 8.0], "fwd": [0.0, 0.70710678, -0.70710678]}
    assert rmspawn.place(sp, "weapon_ak47", "weapon_ak47") == "sv_cheats 1; setpos 100.0 -20.0 72.0; setang 45.0 90.0 0"
    assert rmspawn.place(sp, "weapon_deagle", "weapon_ak47").endswith("; give weapon_ak47; use weapon_ak47")


def test_follow_captures_then_places_once_a_life(run: dict) -> None:
    far = [400.0, 0.0, 0.0]
    assert rmspawn.follow(A, {"on_map": False}, 1100) is None
    assert rmspawn.follow(A, ON, 1100) is None  # no samples yet
    run["put"](s(999, ammo=20), s(1001, gun="weapon_deagle", ammo=7, pos=far), s(1002, ammo=30), s(1003, ammo=29))
    rmspawn.follow(A, ON, 1003)
    assert rmspawn.spot()["pos"] == [0.0, 0.0, 0.0] and run["keys"] == []  # type: ignore[index]  # captured, he is there
    run["put"](s(1100, pos=far, hp=0), s(1101, pos=far, activity="menu"), s(1102, gun="weapon_deagle", pos=far))
    run["ok"] = False
    rmspawn.follow(A, ON, 1102)  # CS2 not in front: tried again on the next look
    run["ok"] = True
    rmspawn.follow(A, ON, 1102 + rmspawn.FRESH_S + 1)  # an old sample: not where he is now
    rmspawn.follow(A, ON, 1103)
    rmspawn.follow(A, ON, 1104)  # this life is done
    assert run["keys"] == ["sv_cheats 1; setpos 0.0 0.0 64.0; setang -0.0 0.0 0; give weapon_m4a1; use weapon_m4a1"] * 2
    run["put"](s(1102, pos=far), s(1200, hp=0, pos=far), s(1201, pos=[50.0, 0.0, 0.0]))  # respawned near it
    rmspawn.follow(A, ON, 1201)
    run["put"](s(1102, pos=far), s(1300, hp=0), s(1301, pos=None, gun="weapon_m4a1"))  # no position: placed
    rmspawn.follow(A, ON, 1301)
    assert len(run["keys"]) == 3 and run["keys"][-1].endswith("setang -0.0 0.0 0")
    assert json.loads(rmspawn.STATE.read_text())["done"] == [1102, 1201, 1301]
    rmspawn.STATE.write_text("[]")
    rmspawn.follow({**A, "started": 1101.0}, ON, 1301)  # another session: its own lives
    assert len(run["keys"]) == 4


def test_follow_unknown_drill_and_broken_state(run: dict) -> None:
    rmspawn.SPOT.write_text(json.dumps({"pos": [0, 0, 0], "fwd": [1, 0, 0]}))
    rmspawn.STATE.write_text("{bad")
    rmgun.PTR.unlink()  # no pointer and no drill: the AK
    run["put"](s(1001, pos=[900.0, 0.0, 0.0]))
    rmspawn.follow({**A, "drill": "gone"}, ON, 1001)
    assert run["keys"] == ["sv_cheats 1; setpos 0.0 0.0 64.0; setang -0.0 0.0 0"]  # its gun: the AK


def test_dmhint_hands_recoil_master_to_it(run: dict) -> None:
    with mock.patch.object(rmspawn, "follow", return_value=None) as f:
        assert dmhint.hint(A, ON, 5.0) is None
    f.assert_called_once_with(A, ON, 5.0)


def test_press_only_into_cs2_in_front(tmp_path: Path) -> None:
    with mock.patch.object(cs2ctl, "cfg_dir", return_value=None):
        assert PRESS("echo x") is False
    run = mock.Mock(side_effect=[mock.Mock(stdout="42\n"), mock.Mock(returncode=0)])
    with mock.patch.object(cs2ctl, "cfg_dir", return_value=tmp_path), \
            mock.patch.object(cs2ctl, "cs2_window", return_value="42"), mock.patch.object(subprocess, "run", run):
        assert PRESS("echo x") is True
        assert "echo x" in (tmp_path / "cs2coach_next.cfg").read_text()
        assert run.call_args.args[0] == ["xdotool", "key", "Scroll_Lock"]
        run.side_effect = [mock.Mock(stdout="7\n")]  # the app in front: no key
        assert PRESS("echo x") is False
        run.side_effect = OSError
        assert PRESS("echo x") is False
