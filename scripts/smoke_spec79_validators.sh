#!/usr/bin/env bash
# Run the three spec79 validators when the skill is present; exit 0 when absent (C-9).

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$(cd "$script_dir/.." && pwd)"
validator="${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh"

if [ ! -f "$validator" ]; then
    exit 0
fi

status=0
for spec in \
    specs/2026-12-scar-eradication-roadmap-compaction.md \
    specs/2026-12-phase-20-pypi-distribution.md \
    specs/2026-12-spec-contract-reconciliation.md; do
    (cd "$root" && bash "$validator" "$spec" --specs-root specs) || status=1
done

exit "$status"
