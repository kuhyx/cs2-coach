#!/usr/bin/env python3
# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""Test runner that auto-creates .venv if missing, then runs pytest under xvfb."""

import logging
import os
from pathlib import Path
import subprocess
import sys
import venv

_log = logging.getLogger(__name__)


def ensure_venv() -> str:
    """Create .venv and install package if it doesn't exist or is incomplete."""
    venv_path = ".venv"
    pip = str(Path(venv_path, "bin", "pip"))
    python = str(Path(venv_path, "bin", "python"))

    if not Path(venv_path).exists():
        _log.warning("Creating virtual environment...")
        venv.create(venv_path, with_pip=True)
        subprocess.check_call([pip, "install", "--upgrade", "pip"])
        subprocess.check_call([pip, "install", "-e", ".[dev]"])
    else:
        # Check if cs2_guard and its newest dependency are importable; if not, reinstall
        try:
            subprocess.check_call(
                [python, "-c", "import cs2_guard, crdt_sync"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except subprocess.CalledProcessError as exc:
            _log.warning("Reinstalling package: import cs2_guard failed: %s", exc)
            subprocess.check_call([pip, "install", "-e", ".[dev]"])
    return python


def main() -> int:
    python = ensure_venv()
    # Run pytest under xvfb
    cmd = [
        "xvfb-run",
        "-a",
        python,
        "-m",
        "pytest",
        "-p",
        "no:cacheprovider",
        "-q",
        "--cov=cs2_guard",
        "--cov-report=term-missing:skip-covered",
        "--cov-fail-under=100",
        *sys.argv[1:],
    ]
    env = os.environ.copy()
    env.pop("DISPLAY", None)  # unset DISPLAY like "env -u DISPLAY"
    result = subprocess.run(cmd, env=env, check=False)  # nosemgrep: dangerous-subprocess-use-tainted-env-args -- list argv; env is this process's own
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
