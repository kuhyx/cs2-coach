#!/usr/bin/env bash
# Every test suite at 100 % line coverage, or a non-zero exit. The nightly run
# on the PC runs this (CLAUDE.md); the git hooks run only the tests of the
# change (tools/gate.sh).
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
# One sentence on the HUD in every drill plugin (CLAUDE.md).
python3 tools/onesentence.py || exit 1
all=0
[[ -z "$changed" ]] && all=1  # nothing changed (a run by hand): every suite
[[ "${COVERAGE_ALL:-0}" == 1 ]] && all=1
grep -qxE 'ALL|pyproject\.toml|uv\.lock|tools/coverage\.sh|tools/app_coverage\.sh|\.githooks/.*' <<<"$changed" && all=1
touches() { [[ $all == 1 ]] || grep -qE "$1" <<<"$changed"; }

suites=()
# SUITES="coach app": exactly these.
if [[ -n "${SUITES:-}" ]]; then touches() { return 1; }; read -ra suites <<<"$SUITES"; fi
touches '^(coach|tests|tools|shield|plugins|drills|cfg|scripts|data)/|^[^/]+\.py$' && suites+=(coach)
touches '^guard/' && suites+=(guard)
touches '^tools/matchfetch/' && suites+=(matchfetch)
# app/ reads one file outside app/ (the round brief's cases, shared with the coach suite), so an app/ that passed
# once with that file is not run again: not for a change of this file, nor in the next worktree (the record is the
# repo's, not the worktree's).
app_passed="$(git rev-parse --path-format=absolute --git-common-dir)/app-coverage-passed"
app_shared=tests/fixtures/round_brief.json
app_key=""
if git diff --quiet -- app tools/app_coverage.sh "$app_shared" && [[ -z "$(git ls-files -o --exclude-standard app)" ]]; then
    app_key="$(git write-tree --prefix=app/) $(git hash-object tools/app_coverage.sh) $(git hash-object "$app_shared")"
fi
if touches '^app/|^tools/app_coverage\.sh$|^tests/fixtures/round_brief\.json$'; then
    if [[ "${COVERAGE_ALL:-0}" != 1 && -n "$app_key" ]] && grep -qxF "$app_key" "$app_passed" 2>/dev/null; then
        echo "== app: this app/ already passed"
    else
        suites+=(app)
    fi
fi

# The coach suite in SHARDS (2026-12-21, a hook: "optimize what you wait for"): the test files split over
# SHARDS pytest processes, each with its own coverage data file, combined and reported once. With
# coverage's sys.monitoring core (COVERAGE_CORE=sysmon, Python 3.12+; the C tracer ran the two heavy files
# at 10 s) the suite takes ~7 s instead of ~31 s on one core; the same 100 % line report.
SHARDS=12
coach_suite() {
    local d="$LOGS/coach" files i j py want rc=0 sh=() pids=()
    mkdir -p "$d"
    # uv only when the venv is not the lock's: each uv call waits for the PC's package count (foss-audit's shim,
    # one lock for all repos), 50 s on a busy PC with nothing to install (2026-12-22). Every shard runs on that venv.
    py="$REPO/.venv/bin/python"
    want="$(cat uv.lock pyproject.toml | sha256sum)"
    if [[ ! -x "$py" || "$(cat .venv/lock-synced 2>/dev/null)" != "$want" ]]; then
        uv sync --frozen --group dev -q || return 1
        echo "$want" > .venv/lock-synced
    fi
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

run_suite() {  # a background job, so its own environment
    # Not git commit's GIT_INDEX_FILE: in a new worktree guard's pip clones kuhyx/utils, and git wrote that repo's 1607
    # files into the index of the commit being made (2026-12-22, twice).
    # shellcheck disable=SC2046  # one variable name a word
    unset $(git rev-parse --local-env-vars) SUITES  # SUITES: the coach suite tests this script
    export COVERAGE_FILE="$LOGS/$1.cov"  # one data file a suite: guard's pytest-cov and coach's coverage run at once and clobbered one file
    case "$1" in
        coach) coach_suite ;;
        guard) (cd guard && python3 scripts/test.py) ;;
        matchfetch) pnpm -C tools/matchfetch test ;;
        app) tools/app_coverage.sh && { [[ -z "$app_key" ]] || echo "$app_key" >> "$app_passed"; } ;;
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
