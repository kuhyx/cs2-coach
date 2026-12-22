#!/usr/bin/env bash
# Every test suite at 100 % line coverage, or a non-zero exit. The git hooks
# (.githooks/pre-commit, pre-push; run.sh points git at them) run this, so a
# commit or push with a failing test or an uncovered line is refused.
# A pass with no unstaged change records the index's tree (.git/coverage-passed), so the
# push of a commit whose tree already passed skips a second identical run (.githooks/pre-push).
#   coach, shield, tools: pytest + coverage (fail_under = 100 in pyproject.toml)
#   guard/: its own runner (xvfb), --cov-fail-under=100
#   tools/matchfetch/: node --test, lib.mjs at 100 % lines, branches, functions
#   app/: flutter test --coverage, every line of lib/ (tools/app_coverage.sh)
set -euo pipefail
REPO="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"
cd "$REPO"
COVERAGE_FILE="$(mktemp -t cs2coach-cov.XXXXXX)"
export COVERAGE_FILE
LOGS="$(mktemp -d -t cs2coach-suites.XXXXXX)"
trap 'rm -rf "$COVERAGE_FILE" "$LOGS"' EXIT

# Only the suites the change touches, all at once (kuhy, 2026-12-18: "the entire thing should not take
# longer than 1 minute"; the app's flutter suite alone took a minute on a plugin change). The change: the
# index against HEAD, and the commits not on the upstream yet (a push). Shared files, no upstream or
# COVERAGE_ALL=1: every suite.
changed="$( { git diff --cached --name-only HEAD 2>/dev/null; git diff --name-only HEAD 2>/dev/null;
              git diff --name-only '@{upstream}...HEAD' 2>/dev/null || echo ALL; } | sort -u)"
# No changed file over 15000 bytes (CLAUDE.md "Limits"; the suites below may be narrowed, this never is).
python3 tools/sizecheck.py <<<"$changed" || exit 1
# One sentence on the HUD in every drill plugin (CLAUDE.md; CI: .github/workflows/one-sentence.yml).
python3 tools/onesentence.py || exit 1
all=0
[[ -z "$changed" ]] && all=1  # nothing changed (a run by hand): every suite
[[ "${COVERAGE_ALL:-0}" == 1 ]] && all=1
grep -qxE 'ALL|pyproject\.toml|uv\.lock|tools/coverage\.sh|tools/app_coverage\.sh|\.githooks/.*' <<<"$changed" && all=1
touches() { [[ $all == 1 ]] || grep -qE "$1" <<<"$changed"; }

suites=()
touches '^(coach|tests|tools|shield|plugins|drills|cfg|scripts|data)/|^[^/]+\.py$' && suites+=(coach)
touches '^guard/' && suites+=(guard)
touches '^tools/matchfetch/' && suites+=(matchfetch)
touches '^app/' && suites+=(app)  # app/ reads nothing in drills/ (no asset, path or fixture of it)

# The coach suite in SHARDS (2026-12-21, a hook: "optimize what you wait for"): the test files split over
# SHARDS pytest processes, each with its own coverage data file, combined and reported once. With
# coverage's sys.monitoring core (COVERAGE_CORE=sysmon, Python 3.12+; the C tracer ran the two heavy files
# at 10 s) the suite takes ~7 s instead of ~31 s on one core; the same 100 % line report.
SHARDS=12
coach_suite() {
    local d="$LOGS/coach" files i j p py rc=0 sh=() pids=()
    mkdir -p "$d"
    # uv once: it syncs the venv, then every shard runs on that venv's Python. Each uv call waits for the PC's
    # package count (foss-audit's shim, one lock for all repos), so 14 of them queued for minutes (2026-12-22).
    py="$(uv run --frozen --group dev python -c 'import sys; print(sys.executable)')" || return 1
    mapfile -t files < <(find tests \( -name 'test_*.py' -o -name '*_test.py' \) | sort)
    for ((i = 0; i < SHARDS; i++)); do
        sh=()
        for j in "${!files[@]}"; do
            if ((j % SHARDS == i)); then sh+=("${files[j]}"); fi
        done
        COVERAGE_CORE=sysmon COVERAGE_FILE="$d/.cov.$i" \
            "$py" -m coverage run -m pytest -q -p no:cacheprovider "${sh[@]}" > "$d/$i.log" 2>&1 &
        pids+=($!)
    done
    for i in "${!pids[@]}"; do
        wait "${pids[i]}" || { rc=1; cat "$d/$i.log"; }
    done
    ((rc == 0)) || return 1
    cat "$d"/*.log | grep -E "passed|failed" || true
    export COVERAGE_FILE="$d/.cov"
    "$py" -m coverage combine -q "$d"/.cov.* && "$py" -m coverage report
}

run_suite() {
    export COVERAGE_FILE="$LOGS/$1.cov"  # one data file a suite: guard's pytest-cov and coach's coverage run at once and clobbered one file
    case "$1" in
        coach) coach_suite ;;
        guard) (cd guard && python3 scripts/test.py) ;;
        matchfetch) pnpm -C tools/matchfetch test ;;
        app) tools/app_coverage.sh ;;
    esac
}

echo "== suites: ${suites[*]:-none} (the change touches only these)"
declare -A pid
for su in "${suites[@]}"; do
    run_suite "$su" > "$LOGS/$su.log" 2>&1 &
    pid[$su]=$!
done
fail=0
for su in "${suites[@]}"; do
    if wait "${pid[$su]}"; then
        echo "== $su: passed"
        tail -n 3 "$LOGS/$su.log"
    else
        echo "== $su: FAILED"
        cat "$LOGS/$su.log"
        fail=1
    fi
done
[[ $fail == 0 ]] || exit 1

# Passed: the tree under test is the index's when nothing tracked is unstaged.
if git diff --quiet 2>/dev/null; then
    PASSED="$(git rev-parse --git-path coverage-passed)"
    { tail -n 49 "$PASSED" 2>/dev/null || true; git write-tree; } > "$PASSED.tmp" && mv "$PASSED.tmp" "$PASSED"
fi
