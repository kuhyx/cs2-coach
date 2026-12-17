#!/usr/bin/env bash
# Video of a practice session: the CS2 monitor at 1080p30 into <XDG videos>/cs2/<time>_<drill>.mkv
# (~/media/videos here: home-tidy sweeps a ~/Videos to ~/inbox; coach.paths.videos_dir)
# (the drill from the coach's data/active.json; "match" for a Premier match).
# CPU x264 (the open NVK driver has no NVENC); the unit runs it at nice 19 and the
# shield keeps it off CS2's cores. mkv stays playable if it is cut off. Ends when
# CS2 exits or the unit is stopped (the coach stops it when the match session ends).
set -euo pipefail
out_dir="$(xdg-user-dir VIDEOS 2>/dev/null || echo "$HOME/Videos")/cs2"
mkdir -p "$out_dir"
# The coach often starts this before CS2 is up (it launches CS2 for the drill): wait for it,
# else the loop below saw no CS2, stopped at once and no video was left (kuhy, 2026-12-15).
for _ in $(seq 1 60); do pgrep -x cs2 >/dev/null && break; sleep 5; done
pgrep -x cs2 >/dev/null || { echo "no CS2 after 5 min: no video"; exit 0; }
echo "CS2 is up: recording"
# The monitor CS2's window is on, else the primary one.
mon=$(xrandr --listactivemonitors | awk 'NR>1 && /\*/ {print $NF; exit}')
win=$(xdotool search --class cs2 2>/dev/null | head -1 || true)
if [[ -n $win ]]; then
    eval "$(xdotool getwindowgeometry --shell "$win")"
    mon=$(xrandr --listactivemonitors | awk -v x="$X" 'NR>1 {split($3, g, /[\/x+]/); if (x >= g[5] && x < g[5] + g[1]) {print $NF; exit}}')
fi
active="$(dirname "$(readlink -f "$0")")/../data/active.json"
tag=$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["drill"])' "$active" 2>/dev/null || echo session)
out="$out_dir/$(date +%F_%H%M%S)_${tag}.mkv"
gpu-screen-recorder -w "${mon:-screen}" -s 1920x1080 -f 30 -k h264 -encoder cpu -q medium \
    -c mkv -a default_output -o "$out" &
rec=$!
# SIGTERM: a background job of a non-interactive shell ignores SIGINT
trap 'kill -TERM $rec 2>/dev/null; wait $rec' TERM INT
# Until the coach's session ends (it stops the unit and removes active.json), not when CS2 exits:
# a crash mid-session stays on video. Run by hand (no session): until CS2 exits.
alive() { if [[ -f $active ]]; then true; else pgrep -x cs2 >/dev/null; fi; }
while kill -0 $rec 2>/dev/null && alive; do sleep 5; done
kill -TERM $rec 2>/dev/null || true
wait $rec || true
