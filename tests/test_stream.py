"""tools/stream: CS2 streamed from the desktop to the laptop (Steam, systemd, ssh, nft faked)."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "tools" / "stream"
SCHEDULE = "MON_WED_MINUTES=1200\nTHU_SUN_MINUTES=1254\nMORNING_END_MINUTES=300\n"
FAKES = {
    "date": 'case $1 in +%u) echo 4 ;; +%H) echo "${HOUR:-09}" ;; +%M) echo 08 ;; esac',
    "sleep": ":",
    "notify-send": ":",
    "setsid": '"$@"',
    "ip": "echo '1.1.1.1 via 10.0.0.1 dev wlan7 src 10.0.0.2'",
    "ssh": 'echo "ssh ${!#}" >>"$CALLS"; exit "${SSH_RC:-0}"',
    "steam": 'echo "steam $*" >>"$CALLS"',
    "sudo": 'echo "sudo $*" >>"$CALLS"; [[ $* != *"-f -" ]] || cat >>"$CALLS"',
    "systemctl": 'echo "systemctl $*" >>"$CALLS"; [[ $* != *is-active* || -n ${ACTIVE:-} ]]',
    "systemd-run": ('echo "systemd-run $*" >>"$CALLS"; [[ $* != *"steam -silent" || -n ${NO_LOGIN:-} ]] || '
                    'echo "Logged On" >>"$HOME/.local/share/Steam/logs/connection_log.txt"'),
    # The stream client shows up on the second look and is gone on the fourth.
    "pgrep": ('[[ $1 != -x ]] || exit "${STEAM_RC:-1}"; echo x >>"$CALLS.n"; '
              'n=$(wc -l <"$CALLS.n"); ((n >= 2 && n < 4))'),
}


@pytest.fixture
def pc(tmp_path: Path):
    for name, body in FAKES.items():
        exe = tmp_path / "bin" / name
        exe.parent.mkdir(exist_ok=True)
        exe.write_text(f"#!/usr/bin/env bash\n{body}\n")
        exe.chmod(0o755)
    (tmp_path / ".local/share/Steam/logs").mkdir(parents=True)
    (tmp_path / "schedule").write_text(SCHEDULE)
    calls = tmp_path / "calls"
    calls.touch()

    def run(script: str, *args: str, **env: str) -> tuple[subprocess.CompletedProcess[str], str]:
        calls.write_text("")
        done = subprocess.run([str(TOOLS / script), *args], check=False, capture_output=True, text=True, timeout=20, env={
            **os.environ, "HOME": str(tmp_path), "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}",
            "CALLS": str(calls), "CS2_STREAM_SCHEDULE": str(tmp_path / "schedule"), **env})
        return done, calls.read_text()

    return run


@pytest.mark.parametrize(("day", "minute", "left"), [
    (4, 1253, 60), (4, 1254, 0), (4, 299, 0), (4, 300, 954 * 60), (3, 1199, 60), (3, 1200, 0)])
def test_seconds_until_the_curfew(tmp_path: Path, day: int, minute: int, left: int):
    (tmp_path / "s").write_text(SCHEDULE)
    out = subprocess.check_output(
        ["bash", "-c", f'source "{TOOLS}/cs2-stream-host"; seconds_left {day} {minute}'],
        text=True, env={**os.environ, "CS2_STREAM_SCHEDULE": str(tmp_path / "s")})
    assert int(out) == left


def test_an_unreadable_schedule_is_curfew(pc):
    done, calls = pc("cs2-stream-host", "start", CS2_STREAM_SCHEDULE="/nonexistent")
    assert done.returncode == 3
    assert "systemd-run" not in calls


def test_host_does_not_start_in_the_curfew(pc):
    done, calls = pc("cs2-stream-host", "start", HOUR="21")
    assert done.returncode == 3
    assert "systemd-run" not in calls


def test_host_starts_until_the_curfew_and_brings_his_video_settings_back(pc, tmp_path: Path):
    video = tmp_path / ".local/share/Steam/userdata/1/730/local/cfg/cs2_video.txt"
    video.parent.mkdir(parents=True)
    video.write_text("his")
    done, calls = pc("cs2-stream-host", "start")
    keep = tmp_path / ".cache/cs2-stream/cs2_video.txt"
    assert done.returncode == 0, done.stderr
    assert "ready, 706 minutes" in done.stdout
    assert calls.count(f"RuntimeMaxSec={706 * 60}") == 2
    assert f"ExecStopPost=/usr/bin/cp -p {keep} {video}" in calls
    assert keep.read_text() == "his"


def test_host_without_video_settings_restores_nothing(pc):
    done, calls = pc("cs2-stream-host", "start")
    assert done.returncode == 0, done.stderr
    assert "ExecStopPost" not in calls


def test_host_leaves_a_steam_on_the_real_screen_alone(pc):
    done, calls = pc("cs2-stream-host", "start", STEAM_RC="0")
    assert done.returncode == 4
    assert "systemd-run" not in calls


def test_host_cleans_up_when_steam_does_not_log_in(pc):
    done, calls = pc("cs2-stream-host", "start", NO_LOGIN="1")
    assert done.returncode == 5
    # Two calls: with a unit that is gone already, systemctl refuses a whole list.
    assert calls.splitlines()[-2:] == ["systemctl --user stop cs2-stream-steam",
                                       "systemctl --user stop cs2-stream-screen"]


def test_laptop_limits_downloads_only_while_the_stream_runs(pc):
    done, calls = pc("cs2-stream", ACTIVE="1")
    assert done.returncode == 0, done.stderr
    order = ["ssh .local/bin/cs2-stream-host start", "systemctl --user stop cs2-laptop-night.service",
             'iifname != "wlan7" accept', "steam steam://nav/games/details/730",
             "sudo -n nft delete table inet cs2_stream", "ssh .local/bin/cs2-stream-host stop",
             "systemctl --user start cs2-laptop-night.service"]
    assert [calls.index(step) for step in order] == sorted(calls.index(step) for step in order)


def test_laptop_changes_nothing_when_the_desktop_refuses(pc):
    done, calls = pc("cs2-stream", SSH_RC="3")
    assert done.returncode == 1
    assert "sudo" not in calls
    assert "steam steam://" not in calls


@pytest.mark.parametrize("script", ["cs2-stream", "cs2-stream-host"])
def test_help_ends_with_the_comment(pc, script: str):
    done, _ = pc(script, "what")
    assert done.returncode == 2
    assert "set -" not in done.stdout
