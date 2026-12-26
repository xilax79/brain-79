#!/usr/bin/env bash
# Owner-gated PyPI AC-7 check: no stale remote feat/* heads (C-6).

if [ "${BRAIN79_OWNER_PYPI_PRECHECK:-}" != "1" ]; then
    printf '%s\n' 'SKIP [NEW S3@pypi--distribution-0dbe8809 AC-7] owner-gated: set BRAIN79_OWNER_PYPI_PRECHECK=1 to run'
    exit 0
fi

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$(cd "$script_dir/.." && pwd)"

output="$(git -C "$root" ls-remote --heads origin 'feat/*' 2>/dev/null)"
rc=$?

if [ "$rc" -eq 0 ] && [ -z "$output" ]; then
    exit 0
fi

exit 1
