#!/usr/bin/env bash
# Install everything cs2-coach needs, then open the app.
#
# Under a second, always (kuhy, 2026-12-28; scripts/background.sh): each step keeps a stamp
# (~/.local/state/cs2-coach/run/) and only works when a file it depends on is newer, or what it
# installs is missing, and then in the background. `./run.sh --force` redoes every step. Steps:
#   1. system tools (uv, node, pnpm, notify-send, xdotool, and
#      pip + tkinter for the system python) via pacman
#   2. Python env (.venv, Python 3.12 fetched by uv) from uv.lock; git hooks (.githooks/:
#      commit and push run the tests of the change)
#   3. the app's Linux build (app/, the same Flutter app as on the phone), only when app/
#      changed since the last build; the Steam helper for match demos (tools/matchfetch/)
#   4. systemd user units (the app's API, input recorder, ingest, weekly report); the API
#      restarts only for new code or a new unit
#   5. app-menu entry "CS2 Coach"
#   6. the daily lock (guard/, system python 3.14 + its systemd timer)
#   7. cs2-shield (shield/): while CS2 runs it gets the V-cache cores and
#      everything else (tests, builds) the other ones; root service, sudo only when it changed.
#      Also the 1000 Hz fix for a Logitech M105 mouse (tools/mousepoll/), if one is plugged in
#   8. the peek server (tools/peekserver/): a CS2 dedicated server of its own (links to Steam's
#      game files; ~70 GB with no game on this disk), Metamod + CounterStrikeSharp, the drill plugins. Updated in the background
#      (cs2-coach-peekserver-update, idle priority) every 6 h or when plugins/ changed
#   9. open the app window (--no-open: none, and the work is done before it returns: the background
#      unit, and scripts/sync_main.sh on each push to origin/main)
set -euo pipefail

REPO="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
readonly REPO
readonly UNIT_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
readonly APP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
readonly STAMPS="${XDG_STATE_HOME:-$HOME/.local/state}/cs2-coach/run"
readonly ALWAYS_ON=(cs2-coach-gui.service cs2-coach-inputrec.service
    cs2-coach-ingest.path cs2-coach-ingest.timer cs2-coach-report.timer cs2-coach-ideas.timer
    cs2-coach-clips.timer)
readonly PEEK_UNIT=cs2-coach-peekserver-update.service
readonly PEEK_EVERY_MIN=360
RESTART_GUI=0

step() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }

# Step stamps: code_of, fresh, begin, done_, later.
# shellcheck source=scripts/stamps.sh
source "$REPO/scripts/stamps.sh"
source "$REPO/scripts/app_builds.sh"
source "$REPO/scripts/phone_step.sh"
source "$REPO/scripts/keyrec_step.sh"
source "$REPO/scripts/background.sh"

# 1. System tools. Maps command -> Arch package.
install_system_tools() {
    step "System tools"
    local -A pkg_for=([uv]=uv [node]=nodejs [pnpm]=pnpm [curl]=curl [qrencode]=qrencode
        [notify-send]=libnotify [git]=git [xdotool]=xdotool)
    local missing=() cmd
    for cmd in "${!pkg_for[@]}"; do
        command -v "$cmd" >/dev/null 2>&1 || missing+=("${pkg_for[$cmd]}")
    done
    # The daily lock runs on the system python: it needs pip and tkinter there (checked again
    # once that python changes: asking it costs a third of a second).
    if ! fresh pytools "$(readlink -f /usr/bin/python3)"; then
        later sudo && return
        begin pytools
        /usr/bin/python3 -m pip --version >/dev/null 2>&1 || missing+=(python-pip)
        /usr/bin/python3 -c "import tkinter" >/dev/null 2>&1 || missing+=(tk)
    fi
    if ((${#missing[@]} == 0)); then
        [[ -f "$STAMPS/pytools.new" ]] && done_ pytools
        echo "all present"
        return
    fi
    echo "missing: ${missing[*]}"
    later sudo && return
    if ! command -v pacman >/dev/null 2>&1; then
        echo "Error: no pacman. Install these with your package manager, then re-run." >&2
        exit 1
    fi
    sudo pacman -S --needed --noconfirm "${missing[@]}"
    rm -f "$STAMPS"/pytools{,.new,.fn,.fn.new}
}

# 2. Python env. uv picks a Python inside requires-python (3.12/3.13) and
# downloads it if the system one (e.g. 3.14) does not fit.
install_python_env() {
    step "Python env"
    # Commits and pushes run the tests of the change (tools/gate.sh); the nightly run runs them all.
    [[ "$(git -C "$REPO" config core.hooksPath || true)" == .githooks ]] \
        || git -C "$REPO" config core.hooksPath .githooks
    if [[ -x "$REPO/.venv/bin/python" ]] && fresh uv "$REPO/pyproject.toml" "$REPO/uv.lock"; then
        echo "up to date"
        return
    fi
    later && return
    begin uv
    (cd "$REPO" && uv sync --locked)
    done_ uv
}

# node packages of DIR (tools/matchfetch/) when its manifest or lockfile changed.
pnpm_install() {
    local dir="$1" name="$2"
    if [[ -d "$dir/node_modules" ]] && fresh "$name" "$dir/package.json" "$dir/pnpm-lock.yaml" \
        "$dir/pnpm-workspace.yaml"; then
        echo "node packages: up to date"
        return
    fi
    later && return
    begin "$name"
    (cd "$dir" && pnpm install --frozen-lockfile --reporter=silent)
    done_ "$name"
    echo "node packages: installed"
}

# 3. The app on the desktop: app/'s Linux build (kuhy, 2026-12-17: "both cs2 desktop and mobile
# should use the same codebase"), each build in a folder of its own, a running window keeps its
# files (scripts/app_builds.sh). Only when a file under app/ changed since.
build_app() {
    step "App (Linux build of app/)"
    local app="$REPO/app"
    app_adopt
    if [[ -x "$APP_BIN" ]] && fresh app "$app/lib" "$app/linux" "$app/pubspec.yaml" \
        "$app/pubspec.lock"; then
        app_prune
        echo "up to date"
        return
    fi
    later && return
    if ! command -v flutter >/dev/null 2>&1; then
        echo "Error: no flutter on PATH (it builds the app)." >&2
        exit 1
    fi
    begin app
    (cd "$app" && flutter build linux --release)
    app_install "$app/build/linux/x64/release/bundle"
    done_ app
    if pgrep -x cs2_coach >/dev/null 2>&1; then
        echo "the open window keeps its build; the next start opens the new one"
    fi
}

# 3b. The Steam helper behind Valve's match demos (coach/matchfetch.py, tools/matchfetch/).
install_matchfetch() {
    step "Match demo fetcher (Steam helper)"
    pnpm_install "$REPO/tools/matchfetch" pnpm-matchfetch
}

# 4. systemd user units, rendered from systemd/ with this checkout's path; written,
# reloaded and restarted only when something changed.
install_units() {
    step "Background services"
    mkdir -p "$UNIT_DIR" "$REPO/inputs"
    local src dst tmp changed=0 states
    tmp="$(mktemp)"
    for src in "$REPO"/systemd/*; do
        dst="$UNIT_DIR/$(basename "$src")"
        sed -e "s#@REPO@#$REPO#g" \
            -e "s#@DISPLAY@#${DISPLAY:-:0}#g" \
            -e "s#@XAUTHORITY@#${XAUTHORITY:-$HOME/.Xauthority}#g" \
            "$src" >"$tmp"
        cmp -s "$tmp" "$dst" && continue
        later && { rm -f "$tmp"; return; }
        cp "$tmp" "$dst"
        changed=1
    done
    rm -f "$tmp"
    if ((changed)); then
        systemctl --user daemon-reload
        RESTART_GUI=1
    fi
    states="$(systemctl --user is-enabled "${ALWAYS_ON[@]}" 2>/dev/null || true)
$(systemctl --user is-active "${ALWAYS_ON[@]}" 2>/dev/null || true)"
    if grep -qvxE 'enabled|active' <<<"$states"; then
        later && return
        systemctl --user enable --quiet --now "${ALWAYS_ON[@]}"
    fi
    # Pick up new code and new units.
    restart_keyrec
    if ((RESTART_GUI)) || ! fresh gui "$REPO/coach"; then
        later && return
        begin gui
        systemctl --user restart cs2-coach-gui.service
        done_ gui
        echo "restarted the GUI"
    fi
    deploy_cfgs
    echo "running: ${ALWAYS_ON[*]}"
}

# CS2's cfgs and the GSI cfg: again when they changed or CS2 lost them (an update, a verify).
deploy_cfgs() {
    local dest
    dest="$(cat "$STAMPS/cfg" 2>/dev/null || true)"
    if [[ -n "$dest" && -f "$dest/gamestate_integration_cs2coach.cfg" ]] \
        && fresh cfg "$REPO/cfg" "$REPO/tools/deploy_cfg.sh" "$REPO/coach/practice.py" "$REPO/coach/paths.py"; then
        return
    fi
    later && return
    # Until CS2 is installed, wait for the download and copy the cfgs in.
    dest="$("$REPO/.venv/bin/python" -c "import sys; sys.path.insert(0, '$REPO')
from coach.paths import cs2_dir
d = cs2_dir()
print(d / 'game/csgo/cfg' if d else '')")"
    if [[ -n "$dest" ]]; then
        begin cfg
        "$REPO/tools/deploy_cfg.sh"
        printf '%s' "$dest" >"$STAMPS/cfg.new"
        done_ cfg
    else
        echo "CS2 not installed yet: cfgs get copied in when its download finishes"
        systemctl --user enable --quiet cs2-coach-deploy.service
        systemctl --user start --no-block cs2-coach-deploy.service
    fi
}

# 5. App-menu entry.
install_desktop_entry() {
    step "App menu entry"
    mkdir -p "$APP_DIR"
    local entry="[Desktop Entry]
Type=Application
Name=CS2 Coach
Comment=Drills, progress, matches and reviews
Exec=$REPO/scripts/open_ui.sh
Icon=$REPO/app/android/app/src/main/res/mipmap-xxxhdpi/ic_launcher.png
Terminal=false
Categories=Game;
StartupWMClass=com.kuhy.cs2_coach"
    [[ "$(cat "$APP_DIR/cs2-coach.desktop" 2>/dev/null)" == "$entry" ]] \
        || printf '%s\n' "$entry" >"$APP_DIR/cs2-coach.desktop"
    echo "$APP_DIR/cs2-coach.desktop"
}

# 6. The daily lock (guard/): pip --user -e on the system python, its timer. An editable
# install: code changes need no new install, only its packaging and units do.
install_guard() {
    step "Daily lock (guard/)"
    local url
    url="$(cat "$HOME"/.local/lib/python3*/site-packages/cs2_guard-*.dist-info/direct_url.json 2>/dev/null || true)"
    if [[ "$url" == *"\"file://$REPO/guard\""* ]] && systemctl --user is-active --quiet cs2-guard.timer \
        && fresh guard "$REPO/guard/pyproject.toml" "$REPO/guard/install.sh" \
            "$REPO"/guard/cs2-guard*.{service,timer,path}; then
        echo "up to date"
        return
    fi
    later && return
    begin guard
    "$REPO/guard/install.sh"
    done_ guard
}

# 7. cs2-shield: a root service, so tests can run while you play. sudo only when the installed
# files differ from shield/ or the service is down.
install_shield() {
    step "cs2-shield (shield/)"
    local s="$REPO/shield" lib=/usr/local/lib/cs2-coach
    if cmp -s "$s/cs2_shield.py" "$lib/cs2_shield.py" && cmp -s "$s/ananicy-cs2.sh" "$lib/ananicy-cs2.sh" \
        && cmp -s "$s/cs2-shield.service" /etc/systemd/system/cs2-shield.service \
        && cmp -s "$s/cs2-coach-ananicy.hook" /etc/pacman.d/hooks/cs2-coach-ananicy.hook \
        && systemctl is-active --quiet cs2-shield.service; then
        echo "up to date"
    elif ! later sudo; then
        "$s/install.sh"
    fi
    if grep -qx c077 /sys/bus/usb/devices/*/idProduct 2>/dev/null; then
        local m="$REPO/tools/mousepoll" ml="$lib/mousepoll"
        if cmp -s "$m/mousepoll.c" "$ml/mousepoll.c" && cmp -s "$m/Makefile" "$ml/Makefile" \
            && cmp -s "$m/mousepoll.sh" "$ml/mousepoll.sh" \
            && cmp -s "$m/cs2-coach-mousepoll.service" /etc/systemd/system/cs2-coach-mousepoll.service \
            && cmp -s "$m/90-cs2-coach-mousepoll.rules" /etc/udev/rules.d/90-cs2-coach-mousepoll.rules; then
            echo "mouse 1000 Hz fix: up to date"
        elif ! later sudo; then
            "$m/install.sh"
        fi
    fi
}

# 8. The drills' own CS2 server (never the Steam client's CS2). steamcmd checks for a minute,
# the plugins build for longer: in the background at idle priority, like coach.peekserver does.
install_peekserver() {
    step "Peek server (tools/peekserver/)"
    local stamp="$STAMPS/peekserver"
    if systemctl --user is-active --quiet "$PEEK_UNIT"; then
        echo "updating in the background: journalctl --user -u $PEEK_UNIT -f"
        return
    fi
    if fresh peekserver "$REPO/plugins" "$REPO/tools/peekserver/install.sh" \
        && [[ -z "$(find "$stamp" -mmin +"$PEEK_EVERY_MIN" -print 2>/dev/null)" ]]; then
        echo "up to date (checked $(date -r "$stamp" +%H:%M); the next check after 6 h)"
        return
    fi
    if pgrep -x cs2-peeksrv >/dev/null 2>&1; then
        echo "a drill runs on it: updated next time"
        return
    fi
    mkdir -p "$STAMPS"
    systemctl --user reset-failed "$PEEK_UNIT" 2>/dev/null || true
    systemd-run --user --unit="$PEEK_UNIT" --collect --quiet --property=Nice=19 \
        --property=CPUWeight=1 --property=IOWeight=1 \
        bash -c 'touch "$1.new" && "$2" && mv -f "$1.new" "$1" && printf "%s\n" "$3" >"$1.fn"' \
        _ "$stamp" "$REPO/tools/peekserver/install.sh" "$(code_of install_peekserver)"
    echo "updating in the background: journalctl --user -u $PEEK_UNIT -f"
}

# 9. Radar images for the app's map view, from the drill server's VPK (Valve's images stay out of
# the repo): again when one is missing (-nt) or the server's CS2 updated, in the background.
install_radar() {
    step "Radar images (coach.radar)"
    local share="$HOME/.local/share/cs2-coach"
    local idx="$share/radar/overviews.json" names="$share/radar/callouts.json" facts="$share/radar/gamefacts.json"
    local vpk="$share/cs2-server/game/csgo/pak01_dir.vpk"
    if [[ ! -f "$vpk" ]]; then
        echo "no server VPK yet: after the peek server's install"
    elif [[ ! "$vpk" -nt "$idx" && ! "$vpk" -nt "$names" && ! "$vpk" -nt "$facts" ]]; then
        echo "up to date"
    elif ! systemctl --user is-active --quiet cs2-coach-radar.service; then
        systemd-run --user --unit=cs2-coach-radar --collect --quiet --property=Nice=19 \
            --property=CPUWeight=1 --property=IOWeight=1 --working-directory="$REPO" \
            "$REPO/.venv/bin/python" -m coach.callouts # radar, names, gamefacts
        echo "extracting in the background: journalctl --user -u cs2-coach-radar -f"
    fi
}

# A clone whose data/ links into the real checkout (kuhy's ~/src/cs2-coach) runs its run.sh:
# else each clone re-installs the guard (25 s) and points the services at its own code.
real_checkout() {
    [[ -L "$REPO/data" ]] || return 1
    local home
    home="$(dirname "$(readlink -f "$REPO/data")")"
    [[ "$home" != "$REPO" && -x "$home/run.sh" ]] && printf '%s\n' "$home"
}

main() {
    local home
    if home="$(real_checkout)"; then
        printf '%s: data/ links to %s: running its run.sh\n' "$REPO" "$home"
        exec "$home/run.sh" "$@"
    fi
    local arg open=1
    for arg in "$@"; do
        case "$arg" in
            --force) rm -rf "$STAMPS" ;;
            --no-open) open=0 ;;
        esac
    done
    quick_or_locked "$open" "$@"
    install_system_tools
    install_python_env
    build_app
    install_phone_app
    install_matchfetch
    install_units
    install_desktop_entry
    install_guard
    install_shield
    install_peekserver
    install_radar
    finish "$open"
}

# Sourceable for testing single steps; runs everything when executed.
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then main "$@"; fi
