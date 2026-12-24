#!/usr/bin/env bash
# gate-test.sh -- run the FULL test suite (stage-final / meta-review / CI).
#
# Equivalent to a bare `uv run pytest -q`, plus the pinned totals check:
# the pytest capture is fed to scripts/check_test_totals.sh, whose
# contract (total>=1048, skipped<=20, no failures/errors/xfail/xpass) and
# printed counts line gate the exit code together with the pytest exit
# code. Development loops must use scripts/dev-test.sh instead; this
# script is for the stage-candidate-final gate, meta-review, and CI.
set -uo pipefail

cd "$(cd "$(dirname "$0")/.." && pwd)"

capture_file="$(mktemp)"
trap 'rm -f "$capture_file"' EXIT

uv run pytest -q "$@" >"$capture_file" 2>&1
pytest_rc=$?
cat "$capture_file"

bash scripts/check_test_totals.sh "$capture_file"
totals_rc=$?

if [ "$pytest_rc" -ne 0 ] || [ "$totals_rc" -ne 0 ]; then
  exit 1
fi
exit 0
