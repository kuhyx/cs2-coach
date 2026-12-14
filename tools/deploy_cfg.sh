#!/usr/bin/env bash
# Copy cs2-coach cfgs into the CS2 cfg folder (re-run after editing cfg/*.cfg).
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
cs2=$("$here/.venv/bin/python" -c "import sys; sys.path.insert(0, '$here'); from coach.paths import cs2_dir; d = cs2_dir(); print(d or '')")
[[ -n "$cs2" ]] || { echo "CS2 not installed yet" >&2; exit 1; }
dest="$cs2/game/csgo/cfg"
install -m 644 "$here"/cfg/*.cfg "$dest/"
echo "deployed $(ls "$here"/cfg/*.cfg | wc -l) cfg(s) to $dest"
(cd "$here" && .venv/bin/python -m coach.practice --install-gsi)
