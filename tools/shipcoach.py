"""tools/ship.py for a change that needs no bot e2e, without the wait for a build slot (2026-12-24).

    uv run --frozen python -m tools.shipcoach -m MESSAGE [--deploy]

Such a ship is a commit, tools/coverage.sh (seconds, 12 shards of about 160 MB) and a push, but stood behind 40 flutter
builds: the PC's build queue cannot tell it from a ship that starts game servers. pyproject.toml names this
module small, so it takes the small lane; a change that touches a drill is refused here and goes through tools/ship.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ship


def main(argv: list[str]) -> int:
    drills = ship.drills_touched(sorted(set(ship.staged()) | set(ship.unpushed()[1])))
    if drills or any(a.startswith("--d") and a != "--deploy" for a in argv):
        print("needs a bot e2e, so a build slot: uv run python tools/ship.py", ", ".join(drills))
        return 1
    return ship.main(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
