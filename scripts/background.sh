# shellcheck shell=bash
# run.sh takes under a second, also when something changed (kuhy, 2026-12-28: "it sohuld NEVER take
# LONGER than 1 second"; sourced by it): his own ./run.sh is QUICK, a step with work says `later`
# (scripts/stamps.sh) and returns. The window opens on what is installed, and a unit does the work
# with `run.sh --no-open`. Only a first install (no Python env or no app yet) runs in the terminal.
readonly INSTALL_UNIT=cs2-coach-install
readonly API_HEALTH="${CS2C_API_URL:-http://127.0.0.1:8765/api/health}"

# quick_or_locked OPEN ARGS...: his run is quick once an app is installed. A full install holds a
# lock instead (two at once, the unit's and scripts/sync_main.sh's, would build in the same folder);
# flock -o keeps the lock out of the children: a Gradle daemon outlives the install.
QUICK=0
quick_or_locked() {
    local open="$1"
    shift
    if ((open)) && [[ -x "$REPO/.venv/bin/python" && -x "$APP_BIN" ]]; then
        # shellcheck disable=SC2034  # read by later (scripts/stamps.sh)
        QUICK=1
        return
    fi
    [[ -z "${CS2C_INSTALL_LOCKED:-}" ]] || return 0
    mkdir -p "$(dirname "$STAMPS")"
    CS2C_INSTALL_LOCKED=1 exec flock -o "$(dirname "$STAMPS")/install.lock" "$REPO/run.sh" "$@"
}

# start_install: the unit for the steps that said `later`. While one runs, a second waits behind it
# (it finds what changed since), never a third.
start_install() {
    ((LATER)) || return 0
    step "Installing the changes in the background"
    local unit
    for unit in "$INSTALL_UNIT" "$INSTALL_UNIT-next"; do
        systemctl --user is-active --quiet "$unit.service" && continue
        # shellcheck disable=SC2016  # expanded by the unit's bash
        systemd-run --user --unit="$unit" --collect --quiet --property=Nice=10 \
            --setenv=DISPLAY="${DISPLAY:-:0}" --setenv=XAUTHORITY="${XAUTHORITY:-$HOME/.Xauthority}" \
            bash -c '"$1" --no-open && exit; rc=$?
                notify-send -a "CS2 Coach" "CS2 Coach: the update failed" "journalctl --user -u $2 -n 50"
                exit "$rc"' _ "$REPO/run.sh" "$unit" || true
        break
    done
    echo "a new app build opens at the next start; log: journalctl --user -u '$INSTALL_UNIT*' -f"
}

# open_window: at once when the coach's API answers; while it starts, the window follows by itself.
open_window() {
    step "Opening CS2 Coach"
    if pgrep -x cs2 >/dev/null 2>&1; then  # never a window over his game (a drill, a match)
        echo "CS2 is running: not now (the app menu's CS2 Coach opens it)"
    elif curl --silent --max-time 0.3 --output /dev/null "$API_HEALTH"; then
        "$REPO/scripts/open_ui.sh"
    else
        setsid nohup "$REPO/scripts/open_ui.sh" >/dev/null 2>&1 &
        echo "the coach is starting: the window opens once it answers"
    fi
}

# finish OPEN: the window first, as the background install may restart the coach's API.
finish() {
    local rc=0
    if (($1)); then open_window || rc=$?; fi
    start_install
    return "$rc"
}
