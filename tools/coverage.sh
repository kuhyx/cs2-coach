#!/usr/bin/env bash
# Every test suite at 100 % line coverage, or a non-zero exit. The git hooks
# (.githooks/pre-commit, pre-push; run.sh points git at them) run this, so a
# commit or push with a failing test or an uncovered line is refused.
#   coach, shield, tools: pytest + coverage (fail_under = 100 in pyproject.toml)
#   guard/: its own runner (xvfb), --cov-fail-under=100
#   web/: vitest with v8 coverage thresholds at 100
#   tools/matchfetch/: node --test, lib.mjs at 100 % lines, branches, functions
#   app/: flutter test --coverage, every line of lib/ (tools/app_coverage.sh)
set -euo pipefail
REPO="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"
cd "$REPO"
COVERAGE_FILE="$(mktemp -t cs2coach-cov.XXXXXX)"
export COVERAGE_FILE
trap 'rm -f "$COVERAGE_FILE"' EXIT

echo "== coach: tests + coverage"
uv run --frozen --group dev coverage run -m pytest -q -p no:cacheprovider tests
uv run --frozen --group dev coverage report

echo "== guard: tests + coverage"
(cd guard && python3 scripts/test.py)

echo "== web: tests + coverage"
pnpm -C web test

echo "== matchfetch Steam helper: tests + coverage"
pnpm -C tools/matchfetch test

echo "== app: tests + coverage"
tools/app_coverage.sh
