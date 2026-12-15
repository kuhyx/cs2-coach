#!/usr/bin/env bash
# Install everything cs2-coach needs, then open the app.
#
# Safe to re-run: each step only does work when something is missing or
# out of date. Steps:
#   1. system tools (uv, node, pnpm, chromium, notify-send, xdotool, and
#      pip + tkinter for the system python) via pacman
#   2. Python env (.venv, Python 3.12 fetched by uv) from uv.lock; git hooks (.githooks/:
#      commit and push need all tests passing at 100 % coverage)
#   3. web app build (web/dist), only when web/ changed since the last build; the Steam helper
#      for match demos (tools/matchfetch/, node packages)
#   4. systemd user units (GUI, input recorder, ingest, weekly report)
#   5. app-menu entry "CS2 Coach"
#   6. the daily lock (guard/, system python 3.14 + its systemd timer)
#   7. cs2-shield (shield/): while CS2 runs it gets the V-cache cores and
#      everything else (tests, builds) the other ones; root service, sudo.
#      Also the 1000 Hz fix for a Logitech M105 mouse (tools/mousepoll/), if one is plugged in
#   8. the peek server (tools/peekserver/): a CS2 dedicated server of its own (~70 GB the
#      first time), Metamod + CounterStrikeSharp, the PeekReplay plugin; kept up to date
#   9. open the app window
set -euo pipefail

REPO="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
readonly REPO
readonly UNIT_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
readonly APP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
readonly ALWAYS_ON=(cs2-coach-gui.service cs2-coach-inputrec.service
    cs2-coach-ingest.path cs2-coach-ingest.timer cs2-coach-report.timer)

step() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }

# 1. System tools. Maps command -> Arch package.
install_system_tools() {
    step "System tools"
    local -A pkg_for=([uv]=uv [node]=nodejs [pnpm]=pnpm [curl]=curl [qrencode]=qrencode
        [notify-send]=libnotify [git]=git [xdotool]=xdotool)
    local missing=() cmd
    for cmd in "${!pkg_for[@]}"; do
        command -v "$cmd" >/dev/null 2>&1 || missing+=("${pkg_for[$cmd]}")
    done
    if ! command -v chromium >/dev/null 2>&1 \
        && ! command -v google-chrome-stable >/dev/null 2>&1; then
        missing+=(chromium)
    fi
    # The daily lock runs on the system python: it needs pip and tkinter there.
    /usr/bin/python3 -m pip --version >/dev/null 2>&1 || missing+=(python-pip)
    /usr/bin/python3 -c "import tkinter" >/dev/null 2>&1 || missing+=(tk)
    if ((${#missing[@]} == 0)); then
        echo "all present"
        return
    fi
    echo "missing: ${missing[*]}"
    if ! command -v pacman >/dev/null 2>&1; then
        echo "Error: no pacman. Install these with your package manager, then re-run." >&2
        exit 1
    fi
    sudo pacman -S --needed --noconfirm "${missing[@]}"
}

# 2. Python env. uv picks a Python inside requires-python (3.12/3.13) and
# downloads it if the system one (e.g. 3.14) does not fit.
install_python_env() {
    step "Python env"
    (cd "$REPO" && uv sync --locked)
    # Commits and pushes need every test green at 100 % coverage (tools/coverage.sh).
    git -C "$REPO" config core.hooksPath .githooks
}

# 3. Web app. Rebuild when any file under web/ (minus build output and
# node_modules) is newer than the built index.html.
build_web() {
    step "Web app"
    local web="$REPO/web" stamp="$REPO/web/dist/index.html"
    (cd "$web" && pnpm install --frozen-lockfile --reporter=silent)
    if [[ -f "$stamp" ]] && [[ -z "$(find "$web" \
        \( -path "$web/node_modules" -o -path "$web/dist" -o -path "$web/.astro" \) -prune \
        -o -type f -newer "$stamp" -print -quit)" ]]; then
        echo "up to date"
        return
    fi
    (cd "$web" && pnpm build)
}

# 3b. The Steam helper behind Valve's match demos (coach/matchfetch.py, tools/matchfetch/).
install_matchfetch() {
    step "Match demo fetcher (Steam helper)"
    (cd "$REPO/tools/matchfetch" && pnpm install --frozen-lockfile --reporter=silent)
}

# 4. systemd user units, rendered from systemd/ with this checkout's path.
install_units() {
    step "Background services"
    mkdir -p "$UNIT_DIR" "$REPO/inputs"
    local src
    for src in "$REPO"/systemd/*; do
        sed -e "s#@REPO@#$REPO#g" \
            -e "s#@DISPLAY@#${DISPLAY:-:0}#g" \
            -e "s#@XAUTHORITY@#${XAUTHORITY:-$HOME/.Xauthority}#g" \
            "$src" >"$UNIT_DIR/$(basename "$src")"
    done
    systemctl --user daemon-reload
    systemctl --user enable --quiet --now "${ALWAYS_ON[@]}"
    # Pick up new code and the new build; the window reloads with a new token.
    systemctl --user restart cs2-coach-gui.service
    # Until CS2 is installed, wait for the download and copy the cfgs in.
    if "$REPO/.venv/bin/python" -c "import sys; sys.path.insert(0, '$REPO')
from coach.paths import cs2_dir
sys.exit(0 if cs2_dir() else 1)"; then
        "$REPO/tools/deploy_cfg.sh"
    else
        echo "CS2 not installed yet: cfgs get copied in when its download finishes"
        systemctl --user enable --quiet cs2-coach-deploy.service
        systemctl --user start --no-block cs2-coach-deploy.service
    fi
    echo "running: ${ALWAYS_ON[*]}"
}

# 5. App-menu entry.
install_desktop_entry() {
    step "App menu entry"
    mkdir -p "$APP_DIR"
    cat >"$APP_DIR/cs2-coach.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=CS2 Coach
Comment=Drills, progress and the year plan
Exec=$REPO/scripts/open_ui.sh
Icon=$REPO/web/public/favicon.svg
Terminal=false
Categories=Game;
StartupWMClass=cs2-coach
EOF
    echo "$APP_DIR/cs2-coach.desktop"
}

# 6. The daily lock (guard/): pip --user -e on the system python, its timer.
install_guard() {
    step "Daily lock (guard/)"
    "$REPO/guard/install.sh"
}

# 7. cs2-shield: a root service, so tests can run while you play.
install_shield() {
    step "cs2-shield (shield/)"
    "$REPO/shield/install.sh"
    if grep -qx c077 /sys/bus/usb/devices/*/idProduct 2>/dev/null; then
        "$REPO/tools/mousepoll/install.sh"
    fi
}

# 8. The replayed peek drill's own CS2 server (never the Steam client's CS2).
install_peekserver() {
    step "Peek server (tools/peekserver/)"
    "$REPO/tools/peekserver/install.sh"
}

main() {
    install_system_tools
    install_python_env
    build_web
    install_matchfetch
    install_units
    install_desktop_entry
    install_guard
    install_shield
    install_peekserver
    step "Opening CS2 Coach"
    "$REPO/scripts/open_ui.sh"
}

# Sourceable for testing single steps; runs everything when executed.
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then main "$@"; fi
