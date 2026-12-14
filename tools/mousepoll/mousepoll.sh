#!/usr/bin/env bash
# Apply mousepoll to the mouse (default Logitech M105 046d:c077, 1000 Hz). Run as root.
# Builds the module for the running kernel once, loads it (it does its work and
# refuses to stay loaded: "Resource temporarily unavailable" is success), then
# rebinds usbhid so its URB restarts at the new interval.
set -euo pipefail
VID=${1:-046d} PID=${2:-c077} INTERVAL=${3:-1}
SRC=/usr/local/lib/cs2-coach/mousepoll
KO=/var/cache/cs2-coach-mousepoll/$(uname -r)/mousepoll.ko
if [[ ! -f $KO ]]; then
    tmp=$(mktemp -d); cp "$SRC"/mousepoll.c "$SRC"/Makefile "$tmp"/
    make -s -C "$tmp" >/dev/null
    install -D -m 0644 "$tmp/mousepoll.ko" "$KO"; rm -rf "$tmp"
fi
insmod "$KO" vid=0x"$VID" pid=0x"$PID" interval="$INTERVAL" 2>/dev/null || true
for dev in /sys/bus/usb/devices/*; do
    [[ -f $dev/idVendor && $(<"$dev/idVendor") == "$VID" && $(<"$dev/idProduct") == "$PID" ]] || continue
    for intf in "$dev"/"$(basename "$dev")":*; do
        name=$(basename "$intf")
        [[ -e $intf/driver ]] && [[ $(basename "$(readlink "$intf/driver")") == usbhid ]] || continue
        echo -n "$name" >/sys/bus/usb/drivers/usbhid/unbind
        echo -n "$name" >/sys/bus/usb/drivers/usbhid/bind
        echo "mousepoll: $name rebound at ${INTERVAL} ms"
    done
done
