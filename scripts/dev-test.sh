#!/usr/bin/env bash
# dev-test.sh -- run ONLY the dev test tier (development loops).
#
# Usage:
#   bash scripts/dev-test.sh                map `git diff` changed files to tests
#                                           (clean tree: full dev tier)
#   bash scripts/dev-test.sh <path>...      run tests for the given paths/nodes
#
# Selection logic lives in scripts/test_tiering.py (shared with the
# tiering unit tests) so bash and Python cannot diverge. Gate-tier files
# (chaos/battle/scale/perf/e2e/cross-platform gauntlet, see
# GATE_FILE_PATTERNS there) are never selected; tests carrying the
# chaos/gauntlet/perf markers are deselected via -m. Every excluded
# gate-tier file is printed. Bare `pytest -q` still runs the full suite;
# the full suite is reserved for scripts/gate-test.sh.
set -uo pipefail

cd "$(cd "$(dirname "$0")/.." && pwd)"

plan_file="$(mktemp)"
trap 'rm -f "$plan_file"' EXIT

if [ "$#" -gt 0 ]; then
  uv run python -m scripts.test_tiering plan -- "$@" >"$plan_file"
else
  uv run python -m scripts.test_tiering plan --git >"$plan_file"
fi
plan_rc=$?
if [ "$plan_rc" -ne 0 ]; then
  cat "$plan_file"
  exit "$plan_rc"
fi

echo "dev-test: excluded gate-tier files (full suite only via scripts/gate-test.sh):"
grep '^EXCLUDED ' "$plan_file" | sed 's/^EXCLUDED /  excluded: /' || true

selected=()
while IFS= read -r line; do
  selected+=("${line#SELECTED }")
done <<EOF
$(grep '^SELECTED ' "$plan_file" || true)
EOF

if [ "${#selected[@]}" -eq 0 ]; then
  echo "dev-test: no dev-tier tests selected (all inputs were gate-tier)."
  exit 0
fi

echo "dev-test: running ${#selected[@]} dev-tier target(s) with marker expr: not chaos and not gauntlet and not perf"
uv run pytest -q -m "not chaos and not gauntlet and not perf" "${selected[@]}"
