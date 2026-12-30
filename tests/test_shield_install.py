"""shield/install.sh with CS2 running: the files go in, the shield restarts only once CS2 has closed."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

INSTALL = Path(__file__).resolve().parent.parent / "shield" / "install.sh"
RESTART = "sudo systemctl restart cs2-shield.service"


def _install(tmp: Path, *, game: bool, active: tuple[str, ...]) -> list[str]:
    """Run install.sh with every system command a stub; returns the commands it ran."""
    log = tmp / "log"
    stubs = {"sudo": "", "pgrep": f"exit {0 if game else 1}",
             "systemctl": f'[[ "$1" != is-active || " {" ".join(active)} " == *" ${{!#}} "* ]]'}
    for name, body in stubs.items():
        f = tmp / name
        f.write_text(f'#!/usr/bin/env bash\necho "{name} $*" >>"{log}"\n{body}\n')
        f.chmod(0o755)
    subprocess.run([INSTALL], env={**os.environ, "PATH": f"{tmp}:{os.environ['PATH']}"}, check=True, capture_output=True)
    return log.read_text().splitlines()


@pytest.mark.parametrize(("game", "active"), [(False, ("cs2-shield.service",)), (True, ())])
def test_restarts_at_once_without_a_game_or_with_the_shield_down(tmp_path: Path, game: bool, active: tuple) -> None:
    cmds = _install(tmp_path, game=game, active=active)
    assert RESTART in cmds and not any("systemd-run" in c for c in cmds)


def test_a_running_game_keeps_its_shield_until_it_closes(tmp_path: Path) -> None:
    cmds = _install(tmp_path, game=True, active=("cs2-shield.service",))
    assert RESTART not in cmds and any("cs2_shield.py" in c for c in cmds)
    (waiter,) = [c for c in cmds if "systemd-run" in c]
    assert "--unit=cs2-shield-restart.service" in waiter
    assert waiter.endswith("while pgrep -x cs2 >/dev/null; do sleep 5; done; systemctl restart cs2-shield.service")


def test_a_second_push_in_the_same_game_uses_the_waiter_there_is(tmp_path: Path) -> None:
    cmds = _install(tmp_path, game=True, active=("cs2-shield.service", "cs2-shield-restart.service"))
    assert RESTART not in cmds and not any("systemd-run" in c for c in cmds)
