#!/usr/bin/env bash
# The Flutter app (app/): flutter test --coverage, then every line of every
# lib/ file covered. A lib file no test loads is missing from lcov.info, so it
# counts as uncovered too (flutter only reports the libraries a test imported).
set -euo pipefail
APP="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/../app" && pwd)"
cd "$APP"
# BUNDLES entry files that import the test files, not one compile and one process a file (46 of them: 335 s on a
# busy PC, 2026-12-22): the same tests, each in a group named after its file, and the same line report.
# OWN_PROCESS: app_player_test opens the real libmpv; its late errors would fail another file's test.
BUNDLES=4
OWN_PROCESS=test/services/app_player_test.dart
rm -rf .dart_tool/bundles && mkdir -p .dart_tool/bundles
mapfile -t tests < <(find test -name '*_test.dart' ! -path "$OWN_PROCESS" | sort)
for ((b = 0; b < BUNDLES && b < ${#tests[@]}; b++)); do
    {
        echo "import 'package:flutter_test/flutter_test.dart';"
        for ((i = b; i < ${#tests[@]}; i += BUNDLES)); do echo "import '../../${tests[i]}' as t$i;"; done
        echo "void main() {"
        for ((i = b; i < ${#tests[@]}; i += BUNDLES)); do echo "  group('${tests[i]}', t$i.main);"; done
        echo "}"
    } > ".dart_tool/bundles/bundle${b}_test.dart"
done
run=(.dart_tool/bundles/*_test.dart)
[[ -f "$OWN_PROCESS" ]] && run+=("$OWN_PROCESS")
# No screen: libmpv (app_player_test) opened his X server, which dropped it on a busy PC, and the run hung (2026-12-22).
env -u DISPLAY -u WAYLAND_DISPLAY flutter test --coverage -r failures-only "${run[@]}"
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
