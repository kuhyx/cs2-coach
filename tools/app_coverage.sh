#!/usr/bin/env bash
# The Flutter app (app/): flutter test --coverage, then every line of every
# lib/ file covered. A lib file no test loads is missing from lcov.info, so it
# counts as uncovered too (flutter only reports the libraries a test imported).
set -euo pipefail
APP="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/../app" && pwd)"
cd "$APP"
flutter test --coverage -r failures-only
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
