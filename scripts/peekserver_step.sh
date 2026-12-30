# shellcheck shell=bash
# run.sh's drill server steps (sourced by it, after stamps.sh): the server, and the images read off it.
readonly PEEK_UNIT=cs2-coach-peekserver-update.service
readonly PEEK_EVERY_MIN=360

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
