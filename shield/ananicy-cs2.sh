#!/usr/bin/env bash
# CS2 above every normal process: nice -15, best IO priority. Run as root; idempotent.
# ananicy-cpp would reset CS2 to its "Game" type (nice -5) every few seconds, and a
# second rule for "cs2" does not override the packaged one (first loaded wins, in
# filesystem order), so this edits the packaged line. The pacman hook
# cs2-coach-ananicy.hook re-runs it after each cachyos-ananicy-rules update.
# Not realtime: SCHED_FIFO/RR could starve Xorg (the mouse) and PipeWire (sound).
set -euo pipefail
readonly RULES=/etc/ananicy.d/00-default/Games/linux-native/linux-native_c.rules
readonly WANT='{ "name": "cs2", "nice": -15, "ioclass": "best-effort", "ionice": 0 }'  # no "type": the Game type's nice -5 would win
[[ -f $RULES ]] || exit 0
grep -qF "$WANT" "$RULES" && exit 0
sed -i -E "s|^\{ \"name\": \"cs2\",.*\}$|$WANT|" "$RULES"
grep -qF "$WANT" "$RULES" || echo "$WANT" >>"$RULES"
systemctl try-restart ananicy-cpp 2>/dev/null || true  # a reload keeps the old rules
echo "ananicy: cs2 at nice -15"
