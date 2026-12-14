#!/bin/bash
# Install cs2-guard for real use, as kuhy (never sudo). Idempotent.

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly REPO_DIR
readonly SYSTEM_PYTHON="/usr/bin/python3"
readonly UNIT_DIR="${HOME}/.config/systemd/user"
readonly UNITS=(cs2-guard.service cs2-guard.timer)

log() { printf 'install: %s\n' "$1" >&2; }
fail() { printf 'install: FAILED -- %s\n' "$1" >&2; exit 1; }

install_packages() {
    log "installing into the system python's user site-packages"
    "$SYSTEM_PYTHON" -m pip install --user --break-system-packages -q -e "$REPO_DIR" \
        || fail "pip install cs2-guard"
}

verify_runtime() {
    "$SYSTEM_PYTHON" -c "import cs2_guard, gatelock, holds, freedays, sickdays; print('imports OK')" \
        || fail "a runtime dependency is missing from the system python"
    (cd / && "$SYSTEM_PYTHON" -m cs2_guard status) || fail "status exited non-zero"
}

install_units() {
    log "installing systemd user units into $UNIT_DIR"
    mkdir -p "$UNIT_DIR"
    local unit
    for unit in "${UNITS[@]}"; do
        install -m 644 "${REPO_DIR}/${unit}" "$UNIT_DIR/"
    done
    systemctl --user daemon-reload
    systemctl --user enable --now cs2-guard.timer
    systemctl --user enable cs2-guard.service
}

main() {
    install_packages
    verify_runtime
    install_units
    log "done -- verdict: python3 -m cs2_guard status"
}

main "$@"
