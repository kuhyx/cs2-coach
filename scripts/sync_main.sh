#!/usr/bin/env bash
# Keep kuhy's checkout on origin/main (kuhy, 2026-12-18: the idea lanes' work "implemented and
# running as soon as they are finished and tested"). Every lane pushes only after its tests and
# bot e2e passed (tools/ship.py, plugins deployed by e2e --deploy); this fast-forwards the real
# checkout to what they pushed and runs run.sh --no-open, so the API, units, app build and peek
# server pick it up. Never a stash, never a merge commit: with local commits not pushed yet, or
# uncommitted files the update would overwrite, it does nothing and tries again next time.
# Started by tools/ship.py right after each push (so a lane's work is live within seconds), and by
# cs2-coach-sync.timer every 15 minutes for a push that did not come through ship.py. A push that
# lands while it installs is taken right after, by the run again at the end.
set -uo pipefail
REPO="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"
cd "$REPO" || exit 1
[[ "$(git rev-parse --abbrev-ref HEAD)" == main ]] || { echo "not on main: left alone"; exit 0; }
git fetch -q origin main || exit 0
old="$(git rev-parse HEAD)"
new="$(git rev-parse origin/main)"
[[ "$old" == "$new" ]] && exit 0
if ! git merge-base --is-ancestor HEAD origin/main; then
    echo "local commits not on origin/main yet: left alone"
    exit 0
fi
if ! git merge -q --ff-only origin/main; then
    echo "uncommitted files in the way: tried again next time"
    exit 0
fi
echo "main ${old:0:7} -> ${new:0:7}: $(git log --oneline "$old..$new" | wc -l) commits"
"$REPO/run.sh" --no-open || exit $?
exec "$REPO/scripts/sync_main.sh"  # a push during the install: taken now (systemd ignores a start while this runs)
