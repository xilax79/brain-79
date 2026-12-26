#!/usr/bin/env bash
# Shared smoke.sh helpers: doctor result filtering (C-10) and PyPI AC-7 gate (C-7).

smoke_doctor_result() {
    local root="$1"
    local rc="$2"
    local output="$3"

    if [ "$rc" -ne 0 ] && [ "$rc" -ne 2 ]; then
        return 1
    fi

    if ! printf '%s\n' "$output" | grep -q '^\[✓\]'; then
        return 1
    fi

    local filter="$root/scripts/smoke_doctor_filter.sh"
    if [ ! -f "$filter" ]; then
        local lib_dir
        lib_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
        filter="$lib_dir/smoke_doctor_filter.sh"
    fi

    local offending
    offending="$(printf '%s' "$output" | bash "$filter")"
    [ -z "$offending" ]
}

smoke_pypi_ac7_check() {
    local root="$1"
    local gate="$root/scripts/smoke_pypi_ac7_gate.sh"
    local output
    local rc

    output="$(bash "$gate")"
    rc=$?

    if [ "${BRAIN79_OWNER_PYPI_PRECHECK:-}" != "1" ]; then
        if [ -n "$output" ]; then
            printf '%s\n' "$output"
        fi
        return 0
    fi

    if declare -F record_pass >/dev/null 2>&1; then
        if [ "$rc" -eq 0 ]; then
            record_pass "NEW S3@pypi--distribution-0dbe8809 AC-7" "git ls-remote --heads origin feat/* returns no rows"
        else
            record_fail "NEW S3@pypi--distribution-0dbe8809 AC-7" "git ls-remote --heads origin feat/* returns no rows"
        fi
    else
        if [ "$rc" -eq 0 ]; then
            pass=$((pass + 1))
        else
            fail=$((fail + 1))
        fi
    fi
    return 0
}
