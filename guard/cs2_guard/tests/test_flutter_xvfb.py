# Copyright (c) 2027 Krzysztof Rudnicki. MIT License.
"""The gate with its real windows, on a display of its own, in a subprocess.

A subprocess, as gatelock refuses to lock from inside pytest.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

GUARD = Path(__file__).resolve().parents[2]
PROGRAM = GUARD / "packages/cs2_guard_gate/build/linux/x64/release/bundle/cs2_guard_gate"
MISSING = [
    p for p in ("xvfb-run", "xdotool", "tesseract", "magick") if shutil.which(p) is None
] + ([] if PROGRAM.exists() else ["build (flutter build linux --release)"])


@pytest.mark.skipif(bool(MISSING), reason=f"no {MISSING}")
@pytest.mark.parametrize(("scene", "story"), [
    ("whole", [
        "the lock holds the keyboard", "the coach said no", "the session runs",
        "the keyboard is free", "the strip is up", "it hides in the game",
        "the lock is back", "exit 0", "grabs left False",
    ]),
    ("dies", [
        "the lock holds the keyboard", "the window died", "Tk holds the keyboard",
        "exit 0", "grabs left False",
    ]),
])
def test_the_gate_with_the_real_program(tmp_path: Path, scene: str, story: list[str]) -> None:
    env = {
        k: v for k, v in os.environ.items()
        if k not in {"DISPLAY", "XAUTHORITY"} and not k.startswith(("PYTEST", "COV"))
    }
    # A lock queue of its own: never behind, or in front of, kuhy's real locks.
    env |= {"PYTHONPATH": str(GUARD), "GATELOCK_RUNTIME_DIR": str(tmp_path / "gl")}
    # The processor draws: a stalled graphics card hangs the display.
    env["LIBGL_ALWAYS_SOFTWARE"] = "1"
    done = subprocess.run(
        ["xvfb-run", "-a", "-s", "-screen 0 1280x1024x24 +extension GLX",
         sys.executable, "-m", "cs2_guard.tests.flutter_driver", str(tmp_path), str(PROGRAM), scene],
        capture_output=True, text=True, timeout=180, env=env, check=False,
    )
    assert done.returncode == 0, done.stderr[-3000:]
    assert json.loads(done.stdout.strip().splitlines()[-1]) == story
    left = subprocess.run(["pgrep", "-f", str(PROGRAM)], capture_output=True, check=False)
    assert not left.stdout
