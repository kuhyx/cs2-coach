#!/bin/bash
# Which windows the lock has on this PC: those in Flutter, or those in Tk, the
# way back. The rules are the same Python for both.
# Usage: scripts/pc_side.sh flutter|python|status
# A window that is on the screen now stays; the next one is of the other kind.
set -euo pipefail

readonly LIVE="$HOME/.local/lib/cs2-guard"
# Where the Flutter program waits while Python is on; a build goes there too.
readonly ASIDE="$LIVE.flutter"

case "${1:-}" in
    python) if [[ -d "$LIVE" ]]; then mv -T "$LIVE" "$ASIDE"; fi ;;
    flutter)
        if [[ -d "$ASIDE" && ! -d "$LIVE" ]]; then mv -T "$ASIDE" "$LIVE"; fi
        [[ -x "$LIVE/cs2_guard_gate" ]] || {
            echo "pc_side: no $LIVE/cs2_guard_gate: run install.sh" >&2
            exit 1
        }
        ;;
    status) ;;
    *)
        echo "usage: scripts/pc_side.sh flutter|python|status" >&2
        exit 2
        ;;
esac
if [[ -x "$LIVE/cs2_guard_gate" ]]; then echo flutter; else echo python; fi
