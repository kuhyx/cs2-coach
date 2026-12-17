#!/usr/bin/env bash
# Open CS2 Coach on the desktop: the same Flutter app as on the phone (app/), its Linux build
# (kuhy, 2026-12-17: "both cs2 desktop and mobile should use the same codebase").
#
# The coach's API is the cs2-coach-gui user unit; this makes sure it is up, then starts the
# installed bundle (run.sh builds it, app_builds.sh: ~/.local/share/cs2-coach/app-current).
# It finds the coach on 127.0.0.1:8765 with data/app_token by itself. One window: a second start raises the first.
set -euo pipefail

readonly UNIT="cs2-coach-gui"
readonly URL="${CS2C_API_URL:-http://127.0.0.1:8765/api/health}"
# shellcheck source=scripts/app_builds.sh
source "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/app_builds.sh"
readonly APP="${CS2C_APP:-$APP_BIN}"
readonly WAIT_SECONDS=15

# Start the unit if it is not running; Restart=always keeps it up after.
ensure_server() {
    if ! systemctl --user is-active --quiet "$UNIT"; then
        systemctl --user start "$UNIT"
    fi
    local waited=0
    until curl --silent --max-time 1 --output /dev/null "$URL"; do
        if ((waited >= WAIT_SECONDS)); then
            echo "Error: $URL did not answer within ${WAIT_SECONDS}s." >&2
            echo "Check: journalctl --user -u $UNIT -n 50" >&2
            return 1
        fi
        sleep 1
        waited=$((waited + 1))
    done
}

main() {
    if [[ ! -x "$APP" ]]; then
        echo "Error: $APP is missing: run ./run.sh (it builds the app)." >&2
        return 1
    fi
    ensure_server
    # its process name: a window of an older build (app.d/) is the open one too
    if pgrep -x cs2_coach >/dev/null 2>&1 && command -v xdotool >/dev/null 2>&1; then
        xdotool search --class "^com\.kuhy\.cs2_coach$" windowactivate 2>/dev/null && { echo "Raised CS2 Coach"; return; }
    fi
    # setsid + nohup: the window must outlive the terminal that ran run.sh.
    setsid nohup "$APP" >/dev/null 2>&1 &
    echo "Opened CS2 Coach ($APP)"
}

main "$@"
