#!/bin/bash
# Install cs2-guard for real use, as kuhy (never sudo). Idempotent.
# Also builds the windows of the lock (packages/cs2_guard_gate); without them it locks in Tk.
# --sync-only: a PC that shows the CS2 status but has no CS2 lock (the laptop).

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly REPO_DIR
readonly SYSTEM_PYTHON="/usr/bin/python3"
readonly UNIT_DIR="${HOME}/.config/systemd/user"
readonly LOCK_UNITS=(cs2-guard.service cs2-guard.timer)
readonly SYNC_UNITS=(cs2-guard-sync.service cs2-guard-sync.timer cs2-guard-sync.path)

log() { printf 'install: %s\n' "$1" >&2; }
fail() { printf 'install: FAILED -- %s\n' "$1" >&2; exit 1; }

install_packages() {
    log "installing into the system python's user site-packages"
    "$SYSTEM_PYTHON" -m pip install --user --break-system-packages -q -e "$REPO_DIR" \
        || fail "pip install cs2-guard"
}

verify_runtime() {
    "$SYSTEM_PYTHON" -c "import cs2_guard, crdt_sync, gatelock, holds, freedays, sickdays; print('imports OK')" \
        || fail "a runtime dependency is missing from the system python"
    (cd / && "$SYSTEM_PYTHON" -m cs2_guard status) || fail "status exited non-zero"
}

install_units() {
    log "installing systemd user units into $UNIT_DIR"
    mkdir -p "$UNIT_DIR"
    local unit units=("${SYNC_UNITS[@]}")
    [[ "$1" == --sync-only ]] || units+=("${LOCK_UNITS[@]}")
    for unit in "${units[@]}"; do
        install -m 644 "${REPO_DIR}/${unit}" "$UNIT_DIR/"
    done
    systemctl --user daemon-reload
    systemctl --user enable --now cs2-guard-sync.timer cs2-guard-sync.path
    systemctl --user start --no-block cs2-guard-sync.service
    [[ "$1" == --sync-only ]] && return
    systemctl --user enable --now cs2-guard.timer
    systemctl --user enable cs2-guard.service
}

build_windows() {
    log "building the windows of the lock"
    "$REPO_DIR/scripts/build_window.sh" >&2 || log "the windows in Flutter are not built: Tk stays"
}

main() {
    install_packages
    verify_runtime
    [[ "${1:-}" == --sync-only ]] || build_windows
    install_units "${1:-}"
    log "done -- verdict: python3 -m cs2_guard status"
}

main "$@"
