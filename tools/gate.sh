#!/usr/bin/env bash
# gate.sh BASE: what the git hooks run (.githooks/pre-commit, pre-push): the size and one-sentence checks,
# then the tests of what changed since BASE, for the few seconds a hook may take (kuhy, 2026-12-24: at most
# 10 s, also on a small laptop). CI runs every suite at 100 % line coverage (tools/coverage.sh,
# .github/workflows/coverage.yml).
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
# Not git commit's GIT_INDEX_FILE and the like: the tests make throwaway repos with git.
changed="$(git diff --name-only "$1"; git diff --cached --name-only "$1")"
# shellcheck disable=SC2046  # one variable name a word
unset $(git rev-parse --local-env-vars)
sort -u <<<"$changed" | python3 tools/sizecheck.py
python3 tools/onesentence.py
TEST_CHANGED_BASE="$1" exec scripts/fit.sh -- scripts/test_changed.sh
