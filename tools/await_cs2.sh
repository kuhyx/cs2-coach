#!/usr/bin/env bash
# Wait until Steam reports CS2 fully installed (StateFlags 4), then copy the
# cfgs in and send a desktop notification. Run by cs2-coach-deploy.service,
# which disables itself afterwards.
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
manifest=$("$here/.venv/bin/python" -c "
import sys; sys.path.insert(0, '$here')
from coach.paths import library_folders
for lib in library_folders():
    m = lib / 'steamapps' / 'appmanifest_730.acf'
    if m.is_file(): print(m); break
")
[[ -n "$manifest" ]] || { echo "no appmanifest_730.acf" >&2; exit 1; }
until grep -qE '"StateFlags"\s+"4"' "$manifest" && "$here/tools/deploy_cfg.sh"; do
  sleep 60
done
notify-send -a cs2-coach "CS2 installed" "cs2-coach configs copied in. Launch CS2 from Steam." || true
