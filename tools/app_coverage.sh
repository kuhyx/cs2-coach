#!/usr/bin/env bash
# The Flutter app (app/): flutter test --coverage, then every line of every
# lib/ file covered. A lib file no test loads is missing from lcov.info, so it
# counts as uncovered too (flutter only reports the libraries a test imported).
set -euo pipefail
APP="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/../app" && pwd)"
cd "$APP"
# Not git commit's own GIT_INDEX_FILE: pub's checkout of a git dependency wrote that package's files into it (2026-12-22).
# shellcheck disable=SC2046  # one variable name a word
unset $(git rev-parse --local-env-vars)
# No screen: libmpv (app_player_test) opened his X server, which dropped it on a busy PC, and the run hung (2026-12-22).
env -u DISPLAY -u WAYLAND_DISPLAY flutter test --coverage -r failures-only
lcov=coverage/lcov.info
fail=0
while IFS= read -r f; do
    if ! grep -qx "SF:$f" "$lcov"; then
        echo "app coverage: $f is loaded by no test"
        fail=1
    fi
done < <(find lib -name '*.dart' | sort)
missed="$(awk -F'[:,]' '/^SF:/ { f = $2 } /^DA:/ && $3 == 0 { print f ":" $2 }' "$lcov")"
if [[ -n "$missed" ]]; then
    echo "app coverage: uncovered lines:"
    echo "$missed"
    fail=1
fi
total="$(awk -F'[:,]' '/^DA:/ { n++ } END { print n + 0 }' "$lcov")"
[[ $fail == 0 ]] && echo "app coverage: 100 % of $total lines"
exit "$fail"
