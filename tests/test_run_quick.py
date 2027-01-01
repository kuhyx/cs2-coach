"""run.sh is under a second, always (kuhy, 2026-12-28): what changed is installed in the background."""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def bash(code: str, tmp: Path, **env: str) -> str:
    """CODE with run.sh's functions; systemctl, systemd-run, sudo and notify-send only write what they were asked."""
    fakes = "".join(f'{c}() {{ echo "{c} $*" >>"$HOME/calls"; {body}; }}; ' for c, body in (
        ("systemctl", '[[ " $FAKE_ACTIVE " == *" ${*: -1} "* ]]'), ("systemd-run", "true"), ("sudo", "return ${FAKE_SUDO:-0}"),
        ("notify-send", "true")))
    r = subprocess.run(["bash", "-c", f'source "{ROOT}/run.sh"; {fakes}{code}'], capture_output=True, text=True, timeout=20,
                       env={"HOME": str(tmp), "PATH": os.environ["PATH"], "FAKE_ACTIVE": "", **env}, check=False)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


def calls(tmp: Path) -> str:
    f = tmp / "calls"
    return f.read_text() if f.exists() else ""


def test_a_phone_build_does_not_make_the_next_run_build_again(tmp_path: Path) -> None:
    # not $HOME/src: the find of his agents' PATH queues a search of that behind the others, over 20 s
    src = tmp_path / "phone/java/io/flutter/plugins/GeneratedPluginRegistrant.java"
    src.parent.mkdir(parents=True)
    (tmp_path / "phone/Main.kt").touch()
    step = f'step_() {{ fresh phone "{tmp_path}/phone" && echo fresh || {{ begin phone; done_ phone; echo built; }}; }}; step_'
    assert bash(step, tmp_path) == "built\n"
    later = time.time() + 5
    src.touch()
    for f in (src, src.parent):
        os.utime(f, (later, later))
    os.utime(src.parent, (1, 1))
    assert bash(step, tmp_path) == "fresh\n"  # flutter writes it on every build
    os.utime(tmp_path / "phone/Main.kt", (later, later))
    assert bash(step, tmp_path) == "built\n"


def test_his_run_builds_nothing_itself(tmp_path: Path) -> None:
    """No stamp at all, so every step has work: the quick run leaves it all to the unit."""
    out = bash('flutter() { echo BUILT; }; uv() { echo BUILT; }; pnpm() { echo BUILT; }; QUICK=1; install_system_tools; '
               'install_python_env; build_app; install_phone_app; install_matchfetch; install_units; install_guard; '
               'deploy_cfgs; restart_keyrec; start_install', tmp_path)
    assert "BUILT" not in out and out.count("changed: installing in the background") == 9
    asked = calls(tmp_path)
    assert "restart" not in asked and "enable --" not in asked and asked.count("systemd-run") == 1
    assert "--unit=cs2-coach-install " in asked and not list((tmp_path / ".config/systemd/user").iterdir())


def test_the_coach_is_installed_before_the_apps_are_built(tmp_path: Path) -> None:
    """kuhy, 2026-12-30, 2 min 5 s after a push: "the install should NOT take longer than 10 seconds"."""
    steps = ["install_system_tools", "install_python_env", "install_units", "install_desktop_entry", "install_guard",
             "install_shield", "install_peekserver", "install_radar", "install_matchfetch", "build_app", "install_phone_app"]
    fakes = "".join(f"{s}() {{ echo {s}; }}; " for s in steps)
    out = bash(f"{fakes}real_checkout() {{ return 1; }}; quick_or_locked() {{ :; }}; main --no-open", tmp_path)
    assert out.split() == steps


@pytest.mark.parametrize(("active", "started"), [
    ("", "--unit=cs2-coach-phone "), ("cs2-coach-phone.service", "--unit=cs2-coach-phone-next "),
    ("cs2-coach-phone.service cs2-coach-phone-next.service", "")])
def test_the_phone_builds_in_a_unit_of_its_own(tmp_path: Path, active: str, started: str) -> None:
    assert "building in the background" in bash("install_phone_app", tmp_path, FAKE_ACTIVE=active)
    asked = calls(tmp_path)
    assert (started in asked and asked.count("systemd-run") == 1) if started else "systemd-run" not in asked


def test_the_phones_unit_builds_it(tmp_path: Path) -> None:
    """Here there is no deploy script (2): it says so, and with no stamp the next run tries again."""
    r = bash("install_phone_app 2>&1", tmp_path, CS2C_PHONE_BUILD="1")
    assert "phone deploy failed (2" in r and "systemd-run" not in calls(tmp_path)
    assert not (tmp_path / ".local/state/cs2-coach/run/phone").exists()


def test_nothing_changed_starts_no_unit(tmp_path: Path) -> None:
    assert bash("QUICK=1; start_install", tmp_path) == "" and calls(tmp_path) == ""


@pytest.mark.parametrize(("active", "started"), [
    ("", "--unit=cs2-coach-install "), ("cs2-coach-install.service", "--unit=cs2-coach-install-next "),
    ("cs2-coach-install.service cs2-coach-install-next.service", "")])
def test_one_install_runs_and_one_waits(tmp_path: Path, active: str, started: str) -> None:
    bash("LATER=1; start_install", tmp_path, FAKE_ACTIVE=active)
    asked = calls(tmp_path)
    assert (started in asked and asked.count("systemd-run") == 1) if started else "systemd-run" not in asked


def test_a_password_is_asked_in_the_terminal(tmp_path: Path) -> None:
    code = "later sudo && echo background || echo terminal"
    assert bash(f"QUICK=1; {code}", tmp_path, FAKE_SUDO="1") == "terminal\n"
    assert bash(f"QUICK=1; {code}", tmp_path).endswith("background\n")
    assert bash(f"QUICK=0; {code}", tmp_path) == "terminal\n"  # the unit's own run does the work


def test_the_window_does_not_wait_for_the_coach(tmp_path: Path) -> None:
    code = 'pgrep() { return 1; }; setsid() { echo "setsid $*" >>"$HOME/calls"; }; open_window; wait'
    start = time.monotonic()
    out = bash(code, tmp_path, CS2C_API_URL="http://127.0.0.1:9/api/health")
    assert time.monotonic() - start < 5 and "opens once it answers" in out and "open_ui.sh" in calls(tmp_path)


def test_each_name_he_types_opens_the_app(tmp_path: Path) -> None:
    bash("install_desktop_entry; install_desktop_entry", tmp_path)
    for name in ("cs2-coach", "cs2coach", "cs-coach", "cscoach"):
        link = tmp_path / ".local/bin" / name
        assert link.resolve() == ROOT / "scripts/open_ui.sh"
        assert os.access(link, os.X_OK)
