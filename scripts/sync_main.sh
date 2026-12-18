#!/usr/bin/env bash
# Keep kuhy's checkout on origin/main and installed (kuhy, 2026-12-18: the idea lanes' work
# "implemented and running as soon as they are finished and tested"; "either there is a new feature
# and we act on it, or there is nothing and we do nothing"). No timer: .githooks/reference-transaction
# starts this (cs2-coach-sync.service) whenever a push or fetch in any worktree moves origin/main, a
# lane's tools/ship.py (its tests and bot e2e passed, plugins deployed by e2e --deploy) or a git push
# by hand (the dm lane's 220e066 at 16:48, pushed by hand after ship.py lost a push race).
# It fast-forwards the real checkout to origin/main and runs run.sh --no-open, so the API, units,
# app build and peek server pick it up. Never a stash, never a merge commit: with local commits not
# pushed yet, or uncommitted files the update would overwrite, it leaves the checkout alone. What
# was installed last is kept in a stamp, not read off HEAD: a push skipped that way is installed
# by the next one, even when that push came from this checkout (its pull --rebase already brought
# the skipped commits in, so HEAD is origin/main, but they were never installed).
# A push that lands while it installs is taken right after, by the run again at the end.
set -uo pipefail
REPO="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"
STAMP="${XDG_STATE_HOME:-$HOME/.local/state}/cs2-coach/sync-installed"
cd "$REPO" || exit 1
[[ "$(git rev-parse --abbrev-ref HEAD)" == main ]] || { echo "not on main: left alone"; exit 0; }
git fetch -q origin main || exit 0
new="$(git rev-parse origin/main)"
done_="$(cat "$STAMP" 2>/dev/null || true)"
[[ "$done_" == "$new" ]] && exit 0
old="$(git rev-parse HEAD)"
if [[ "$old" != "$new" ]]; then
    if ! git merge-base --is-ancestor HEAD origin/main; then
        echo "local commits not on origin/main yet: left alone"
        exit 0
    fi
    if ! git merge -q --ff-only origin/main; then
        echo "uncommitted files in the way: the next push takes it"
        exit 0
    fi
fi
echo "main ${done_:0:7} -> ${new:0:7} (checkout was at ${old:0:7})"
"$REPO/run.sh" --no-open || exit $?
mkdir -p "$(dirname "$STAMP")" && echo "$new" >"$STAMP"
exec "$REPO/scripts/sync_main.sh"  # a push during the install: taken now (systemd ignores a start while this runs)
