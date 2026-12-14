#!/usr/bin/env bash
# Install the 1000 Hz fix for the Logitech M105 (root files; needs sudo). Idempotent.
set -euo pipefail
HERE="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
LIB=/usr/local/lib/cs2-coach/mousepoll
sudo install -D -m 0644 "$HERE/mousepoll.c" "$LIB/mousepoll.c"
sudo install -D -m 0644 "$HERE/Makefile" "$LIB/Makefile"
sudo install -D -m 0755 "$HERE/mousepoll.sh" "$LIB/mousepoll.sh"
sudo install -D -m 0644 "$HERE/cs2-coach-mousepoll.service" /etc/systemd/system/cs2-coach-mousepoll.service
sudo install -D -m 0644 "$HERE/90-cs2-coach-mousepoll.rules" /etc/udev/rules.d/90-cs2-coach-mousepoll.rules
sudo systemctl daemon-reload
sudo udevadm control --reload
sudo systemctl start cs2-coach-mousepoll.service
