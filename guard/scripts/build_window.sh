#!/bin/bash
# Builds the windows of the lock (packages/cs2_guard_gate) into one folder, by
# default the one that cs2_guard/_flutter.py starts them from. Nothing is built
# when packages/ is the same as in the last build. On a PC that is on the Python
# side (scripts/pc_side.sh) the build waits beside it.
# Usage: scripts/build_window.sh [FOLDER]
set -euo pipefail
live="$HOME/.local/lib/cs2-guard"
if [[ -d "$live.flutter" ]]; then live="$live.flutter"; fi
out="$(realpath -m "${1:-$live}")"
cd "$(dirname "${BASH_SOURCE[0]}")/.."

tree=""
if [[ -z "$(git status --porcelain -- packages)" ]]; then
    tree="$(git rev-parse HEAD:./packages)"
fi
if [[ -n "$tree" && "$(cat "$out/source_tree" 2>/dev/null || true)" == "$tree" ]]; then
    echo "build_window: packages/ unchanged, build skipped"
    exit 0
fi

(cd packages/cs2_guard_gate && flutter pub get --enforce-lockfile &&
    flutter build linux --release)

# The new folder comes whole, by a rename: the timer may start the lock now.
mkdir -p "$(dirname "$out")"
new="$(mktemp -d "$(dirname "$out")/.cs2_guard.XXXXXX")"
trap 'rm -rf "$new"' EXIT
cp -R packages/cs2_guard_gate/build/linux/x64/release/bundle/. "$new"
[[ -x "$new/cs2_guard_gate" ]] || {
    echo "build_window: the build left no program" >&2
    exit 1
}
if [[ -n "$tree" ]]; then echo "$tree" >"$new/source_tree"; fi
chmod 755 "$new"
rm -rf "$out.old"
if [[ -e "$out" ]]; then mv "$out" "$out.old"; fi
mv "$new" "$out"
rm -rf "$out.old"
trap - EXIT
echo "build_window: $out has the windows of $(git rev-parse --short HEAD)"
