#!/usr/bin/env bash
# check_test_totals.sh -- verify pytest totals against the pinned thresholds
# (SPEC-202612 C-46/C-53).
#
# Modes:
#   bash scripts/check_test_totals.sh            run `uv run pytest -q`, parse its output
#   bash scripts/check_test_totals.sh <capture>  parse the given capture file instead
#
# The script reads the counts from the final undecorated pytest summary line,
# prints total=<N> passed=<N> failed=<N> skipped=<N> xfailed=<N> xpassed=<N>
# errors=<N> (total is the segment sum; absent segments count as 0), and
# exits nonzero when any threshold fails (total >= 1048, skipped <= 20,
# failed/errors/xfailed/xpassed = 0) or no summary line parses (printing no
# counts line in that case). No-argument mode also exits nonzero when the
# pytest run itself exits nonzero.

set -uo pipefail

pytest_rc=0
run_mode=0
tmp_file=""
cleanup() {
  if [ -n "$tmp_file" ]; then
    rm -f "$tmp_file"
  fi
}
trap cleanup EXIT

if [ "$#" -ge 1 ]; then
  capture_file="$1"
else
  run_mode=1
  tmp_file="$(mktemp)"
  uv run pytest -q >"$tmp_file" 2>&1
  pytest_rc=$?
  capture_file="$tmp_file"
fi

summary_line=""
if [ -f "$capture_file" ]; then
  summary_line="$(grep -E '^[0-9]+ [a-z]+(, [0-9]+ [a-z]+)* in [0-9.]+s( \([^)]*\))?$' "$capture_file" | tail -n 1)"
fi

if [ -z "$summary_line" ]; then
  # Pytest no-tests-ran form parses as all-zero counts (then fails the total
  # threshold below); every other unparseable capture stays silent.
  if [ -f "$capture_file" ] && grep -Eq '^no tests ran in [0-9.]+s( \([^)]*\))?$' "$capture_file"; then
    counts="0 0 0 0 0 0 0"
  else
    exit 1
  fi
else
  # Count in exact signed 64-bit bash arithmetic. A count token longer than
  # 18 digits does not fit safely and makes the whole line unparseable.
  passed=0; failed=0; skipped=0; xfailed=0; xpassed=0; errors=0; bad=0
  old_ifs=$IFS
  IFS=',' read -ra raw_segments <<<"$summary_line"
  IFS=$old_ifs
  for seg in "${raw_segments[@]}"; do
    seg="${seg# }"
    seg="${seg%% in *}"
    read -r num word _ <<<"$seg"
    case "$num" in
      *[!0-9]*|'') continue ;;
    esac
    if [ "${#num}" -gt 18 ]; then
      bad=1
      continue
    fi
    v=$((10#$num))
    case "$word" in
      passed) passed=$v ;;
      failed) failed=$v ;;
      skipped) skipped=$v ;;
      xfailed) xfailed=$v ;;
      xpassed) xpassed=$v ;;
      error|errors) errors=$v ;;
    esac
  done
  if [ "$bad" -ne 0 ]; then
    exit 1
  fi
  total=$((passed + failed + skipped + xfailed + xpassed + errors))
  counts="$total $passed $failed $skipped $xfailed $xpassed $errors"
fi

read -r total passed failed skipped xfailed xpassed errors <<<"$counts"

printf 'total=%s passed=%s failed=%s skipped=%s xfailed=%s xpassed=%s errors=%s\n' \
  "$total" "$passed" "$failed" "$skipped" "$xfailed" "$xpassed" "$errors"

exit_code=0
if [ "$total" -lt 1048 ] || [ "$skipped" -gt 20 ] || [ "$failed" -ne 0 ] \
  || [ "$errors" -ne 0 ] || [ "$xfailed" -ne 0 ] || [ "$xpassed" -ne 0 ]; then
  exit_code=1
fi
if [ "$run_mode" -eq 1 ] && [ "$pytest_rc" -ne 0 ]; then
  exit_code=1
fi
exit "$exit_code"
