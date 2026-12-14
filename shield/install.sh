#!/usr/bin/env bash
# Install cs2-shield as a root system service. Idempotent; needs sudo.
# The script is copied out of the checkout: root should not run code from $HOME.
set -euo pipefail

HERE="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
readonly HERE
readonly LIB=/usr/local/lib/cs2-coach
readonly UNIT=/etc/systemd/system/cs2-shield.service

sudo install -D -m 0644 "$HERE/cs2_shield.py" "$LIB/cs2_shield.py"
sudo install -D -m 0644 "$HERE/cs2-shield.service" "$UNIT"
sudo systemctl daemon-reload
sudo systemctl enable --quiet cs2-shield.service
sudo systemctl restart cs2-shield.service
echo "cs2-shield: $(systemctl is-active cs2-shield.service)"
