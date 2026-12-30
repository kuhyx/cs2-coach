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
    "steam": 'echo "steam $*" >>"$CALLS"; echo "$DISPLAY" >>"$CALLS.display"',
    "sudo": 'echo "sudo $*" >>"$CALLS"; [[ $* != *"-f -" ]] || cat >>"$CALLS"',
    "systemctl": ('echo "systemctl $*" >>"$CALLS"; case $* in *is-active*screen) [[ -z ${NO_SCREEN:-} ]] ;; '
                  '*is-active*) [[ -n ${ACTIVE:-} ]] ;; *Environment*) echo "A=b DISPLAY=:181 C=d" ;; esac'),
    "systemd-run": ('echo "systemd-run $*" >>"$CALLS"; [[ $* == *"steam -silent" ]] || exit 0; '
                    '[[ -z ${NO_UNIT:-} ]] || exit 1; [[ -n ${NO_LOGIN:-} ]] || '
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
        done = subprocess.run([str(TOOLS / script), *args], check=False, capture_output=True, text=True, timeout=120, env={
            **os.environ, "HOME": str(tmp_path), "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}",
            "CALLS": str(calls), "CS2_STREAM_SCHEDULE": str(tmp_path / "schedule"), "DISPLAY": ":0",
            "CS2_STREAM_SOCKETS": str(tmp_path / "sockets"), **env})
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


VIDEO = '\t"setting.defaultres"\t\t"{}"\n\t"setting.defaultresheight"\t\t"{}"\n\t"setting.fullscreen"\t\t"0"\n'


@pytest.mark.parametrize("left_over", [False, True])
def test_host_starts_until_the_curfew_and_brings_his_video_settings_back(pc, tmp_path: Path, left_over: bool):
    video = tmp_path / ".local/share/Steam/userdata/1/730/local/cfg/cs2_video.txt"
    keep = tmp_path / ".cache/cs2-stream/cs2_video.txt"
    video.parent.mkdir(parents=True)
    video.write_text(VIDEO.format(3840, 2160))
    if left_over:  # the last stream had no clean end: the copy is his, the live file is not
        keep.parent.mkdir(parents=True)
        keep.write_text(VIDEO.format(2560, 1440))
    done, calls = pc("cs2-stream-host", "start")
    assert done.returncode == 0, done.stderr
    assert "ready, 706 minutes" in done.stdout
    assert calls.count(f"RuntimeMaxSec={706 * 60}") == 2
    assert "Xvfb :180 -screen 0 1280x1024x24" in calls
    assert f"ExecStopPost=/usr/bin/mv -f {keep} {video}" in calls
    assert video.read_text() == VIDEO.format(1280, 1024)
    assert keep.read_text() == (VIDEO.format(2560, 1440) if left_over else VIDEO.format(3840, 2160))


@pytest.mark.parametrize(("fault", "code"), [("NO_SCREEN", 6), ("NO_UNIT", 7)])
def test_host_leaves_his_video_settings_alone_when_a_unit_does_not_start(pc, tmp_path: Path, fault: str, code: int):
    video = tmp_path / ".local/share/Steam/userdata/1/730/local/cfg/cs2_video.txt"
    video.parent.mkdir(parents=True)
    video.write_text(VIDEO.format(3840, 2160))
    done, calls = pc("cs2-stream-host", "start", **{fault: "1"})
    assert done.returncode == code
    assert video.read_text() == VIDEO.format(3840, 2160)
    assert not (tmp_path / ".cache/cs2-stream/cs2_video.txt").exists()
    assert ("steam -silent" in calls) == (fault == "NO_UNIT")


def test_host_never_takes_the_screen_of_another_session(pc, tmp_path: Path):
    (tmp_path / "sockets").mkdir()
    (tmp_path / "sockets/X180").touch()
    _, calls = pc("cs2-stream-host", "start")
    assert "Xvfb :181 " in calls
    assert "--setenv=DISPLAY=:181 " in calls


def test_host_stops_steam_on_its_own_screen(pc, tmp_path: Path):
    done, calls = pc("cs2-stream-host", "stop", ACTIVE="1")
    assert done.returncode == 0, done.stderr
    assert "steam -shutdown" in calls
    assert (tmp_path / "calls.display").read_text() == ":181\n"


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
