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
# the public browser version's branches exist only with SITE_APP: its tests run
# once more that way, at the same time as the main run, into their own file.
# A line counts as covered when either run hit it (--merge-coverage does not
# carry the first run's hits over). One pub get first: the two must not race.
flutter pub get >/dev/null
mkdir -p coverage
rm -f coverage/lcov.info coverage/lcov.site.info
site_run() {
    env -u DISPLAY -u WAYLAND_DISPLAY flutter test --no-pub --coverage --coverage-path=coverage/lcov.site.info \
        --dart-define=SITE_APP=true -r failures-only test/site >coverage/site.log 2>&1
}
# At night (COVERAGE_ALL=1) every suite runs at once, and two Dart compilers of 1.4 GB beside them passed the 4 GB a
# run may take: the kernel killed it (2026-12-24). There the second one starts when the first has ended.
site=""
[[ "${COVERAGE_ALL:-0}" == 1 ]] || { site_run & site=$!; }
main=0
env -u DISPLAY -u WAYLAND_DISPLAY flutter test --no-pub --coverage -r failures-only "${run[@]}" || main=$?
if [[ -n "$site" ]]; then wait "$site"; else site_run; fi || { cat coverage/site.log; exit 1; }
[[ $main == 0 ]] || exit "$main"
lcov=coverage/lcov.merged.info
awk -F'[:,]' '/^SF:/ { f = $2 } /^DA:/ { hits[f ":" $2] += $3; seen[f] = 1 }
    END { for (k in hits) { split(k, p, ":"); by[p[1]] = by[p[1]] "DA:" p[2] "," hits[k] "\n" }
          for (f in seen) printf "SF:%s\n%send_of_record\n", f, by[f] }' \
    coverage/lcov.info coverage/lcov.site.info >"$lcov"
fail=0
while IFS= read -r f; do
    if ! grep -qx "SF:$f" "$lcov"; then
        echo "app coverage: $f is loaded by no test"
        fail=1
    fi
# files_web.dart imports dart:js_interop, which no VM test can load: it is
# checked in the browser by the site publisher and by hand. site_app.dart,
# files.dart, plan_data*.dart and *.g.dart are consts and exports: no line to cover
done < <(find lib -name '*.dart' ! -path lib/site/files_web.dart \
    ! -path lib/site_app.dart ! -path lib/site/files.dart \
    ! -path 'lib/site/plan_data*.dart' ! -path '*.g.dart' | sort)
missed="$(awk -F'[:,]' '/^SF:/ { f = $2 } /^DA:/ && $3 == 0 { print f ":" $2 }' "$lcov")"
if [[ -n "$missed" ]]; then
    echo "app coverage: uncovered lines:"
    echo "$missed"
    fail=1
fi
total="$(awk -F'[:,]' '/^DA:/ { n++ } END { print n + 0 }' "$lcov")"
[[ $fail == 0 ]] && echo "app coverage: 100 % of $total lines"
exit "$fail"
