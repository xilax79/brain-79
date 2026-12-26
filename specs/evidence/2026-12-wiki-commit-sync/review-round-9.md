# Review round 9 — SPEC-202612-wiki-commit-sync

Confirmatory pass 2 (schema-2 priced protocol). Budget: 6 credits (blocker 4, major 2, minor 0).
Scope: lines changed by the pass-2 patches against `contract-snapshot-pass2-start.md`.

## Diff audit summary

- `verification_commands`: added existing `tests/test_phase17_merge_migrate_doctor.py`. File exists and its hook-anchor test remains compatible with C-14.
- `adversarial.rounds`: 7 -> 8, consistent with the eight recorded ledger rows.
- C-2: symlink containment now resolves the real project root. Matches the repository's `Path.resolve()`/`is_relative_to` behavior in `src/brain79/core/drift.py`. The containment statement and the uncomputable-list escape condition agree.
- C-4: the path-name exception now explicitly covers both prohibited substrings (warn-mode `--no-verify` and force commit flag), consistent with C-15 and Invariants bullet 6.
- C-6: type-change coverage now references the C-2 digest/deletion rule; deleted `.brain-79` markdown files match the C-2 trigger regex and are excluded from C-1 by `--diff-filter=ACMT`, so declaring them firing neither branch is accurate. Deleting `drift.lock` also fires neither branch (C-1 excludes D, C-2/C-8 treat the index lock as absent).
- C-9: chmod-hint scope now names non-executable regular-file hooks, which removes the misleading hint for non-regular paths (directories/symlinks). Consistent with the lstat classification precedence and C-10 preservation rules.
- C-11: exact sentence plus 6800-byte AGENTS cap remains testable via `tests/test_init_project.py:341`; condensing prose is compatible with the compatibility-anchor test.
- C-13: C-14 added to required substring assertions; traceable through AC-13 matrix test and AC-14.
- AC-14: title and Test ref updated to the literal-anchor coverage in C-14; no stale old ref remains in spec or dossier.
- Dossier constants ledger counts verified against current contract (all 19 rows match).
- Dossier guarantee inventory row 5 verified against C-8 index-entry absence and ignored working-tree lock.
- One minor evidence inconsistency remains in the dossier Alternatives section.

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-1 | minor | introduced-by pass-2 C-9 clarification | `specs/evidence/2026-12-wiki-commit-sync/dossier.md:121` | The changed C-9 line limits the `chmod +x` hint to non-executable regular-file hooks, but the dossier Alternatives section still says "any non-executable existing hook reports `warning` with a chmod hint", which contradicts the narrowed non-regular-path scope. | Update the Alternatives sentence to say any non-executable regular-file hook reports `warning` with a `chmod +x` hint. |

Credits used: 4*0 + 2*0 = 0 (<= 6).

PASS
