#!/usr/bin/env bash
# Install cs2-shield as a root system service. Idempotent; needs sudo.
# The script is copied out of the checkout: root should not run code from $HOME.
set -euo pipefail

HERE="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
readonly HERE
readonly LIB=/usr/local/lib/cs2-coach
readonly UNIT=/etc/systemd/system/cs2-shield.service
readonly WAITER=cs2-shield-restart.service

sudo install -D -m 0644 "$HERE/cs2_shield.py" "$LIB/cs2_shield.py"
sudo install -D -m 0644 "$HERE/cs2-shield.service" "$UNIT"
sudo install -D -m 0755 "$HERE/ananicy-cs2.sh" "$LIB/ananicy-cs2.sh"
sudo install -D -m 0644 "$HERE/cs2-coach-ananicy.hook" /etc/pacman.d/hooks/cs2-coach-ananicy.hook
sudo "$LIB/ananicy-cs2.sh"
sudo systemctl daemon-reload
sudo systemctl enable --quiet cs2-shield.service
# Safe while he plays (kuhy, 2026-12-30: push it "even if session AND game is running"): a restart gives
# CS2's cores to the builds for a moment, so with CS2 up a root unit of its own restarts the shield once
# CS2 has closed. The old code guards this game to its end; a reboot before that starts the new one.
if systemctl is-active --quiet cs2-shield.service && pgrep -x cs2 >/dev/null; then
    systemctl is-active --quiet "$WAITER" || sudo systemd-run --quiet --collect --unit="$WAITER" /bin/sh -c \
        'while pgrep -x cs2 >/dev/null; do sleep 5; done; systemctl restart cs2-shield.service'
    echo "cs2-shield: installed, CS2 is running: it restarts when CS2 closes"
    exit 0
fi
sudo systemctl restart cs2-shield.service
echo "cs2-shield: $(systemctl is-active cs2-shield.service)"
