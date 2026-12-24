# Adversarial review round 6 (fresh cycle, pass 2 of 2) — SPEC-202612-spec-contract-reconciliation

- Reviewer model: opencode-go/subq-savant-1.4-free, effort high.
- Protocol: spec79 schema 2, fresh cycle pass 2, budget 6 credits (blocker 4, major 2, minor 0).
- Blind to the author session. No spec or product code was edited; this report is the only write.
- Worktree updated with `git merge --ff-only feat/wiki-quality-e1-spec-contract` to `b2b8aaf`.
- Scope restriction honoured: only hunks changed since `specs/evidence/2026-12-spec-contract-reconciliation/contract-snapshot-pass1.md` were reviewed (snapshot diff), plus the dossier ledger context.
- Credits spent: 3 majors x 2 = 6. Budget not exceeded.

## Verification performed

- Snapshot diff reviewed hunk by hunk; the newest patch (`18723c9..b2b8aaf`) read separately.
- Changed path claims checked against current files: ADR-019 locators 61, 68, 69, 70, 71-72, 73, 83, 84, 85; `tests/test_specs_governance.py` (schema-2 detection at line 145, `test_validate_specs_directory_detects_duplicates_and_illegal_subdirs` at line 609); `specs/archive/2026-12-remove-handoff-feature.md:9` and its dossier file; the active dossier; `.brain-79/architecture/roadmap-industrial-scale.md:48`; `AGENTS.md:52`; `CLAUDE.md:19`; `.brain-79/SCHEMA.md:99`.
- `bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-spec-contract-reconciliation.md --specs-root specs` exits 0 with a density advisory (157 lines, 55 C items, 49 ACs).
- All `context_refs` exist.
- Every C-1..C-55 is verified by exactly one AC, and every AC is assigned to exactly one slice.

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-1 | major | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:129` (AC-5 Test ref) | The node id is malformed: `tests/test_specs_governance.py::tests/test_validate_specs_directory_detects_duplicates_and_illegal_subdirs` repeats the `tests/` prefix after `::`. The intended node exists at `tests/test_specs_governance.py:609`. Witness: the literal node string -> reading1 (literal) pytest reports the node does not exist / no tests ran != reading2 (intended `tests/test_specs_governance.py::test_validate_specs_directory_detects_duplicates_and_illegal_subdirs`) 1 passed; deciding test: `tests/test_specs_governance.py::test_validate_specs_directory_detects_duplicates_and_illegal_subdirs`. | Remove the duplicated `tests/` segment. |
| SP-2 | major | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:92` (C-49), `:127-129` (AC-5) | C-49 now requires an error when `specs/evidence` **or** `specs/archive` is not a directory, but AC-5 cites only `test_governance_rejects_evidence_path_not_directory` (C-54, evidence path). Nothing exercises the `specs/archive` case. Witness: `specs/archive` as a regular file -> reading1 (C-49: error naming `specs/archive`) error != reading2 (AC-5's cited tests build no such fixture) no error; deciding test: none. | Add a `specs/archive` non-directory assertion (extend C-54's test or add a node) and cite it in AC-5. |
| SP-3 | major | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:88` (C-45), `:96` (C-53), `:154-157` (AC-12) | C-45 adds an optional capture-file mode and C-53 pins parsing, output format, and nonzero exits, but AC-12 runs only `bash scripts/check_test_totals.sh` with no argument on the green suite. Neither the capture mode, the exact stdout format, nor a threshold failure is exercised. Witness: capture file `1027 passed, 20 skipped, 1 xfailed` -> reading1 (C-53: xfailed=1 fails C-46, exit nonzero) nonzero != reading2 (AC-12 never passes a capture file, so the mode is untested) zero; deciding test: none. | Add AC coverage that feeds a capture with a failing threshold and asserts nonzero exit plus the exact counts line, and one that asserts the no-summary exit. |
| SP-4 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:89` (C-43), `:95` (C-52) | C-52 repeats C-43's state-file provenance clause almost verbatim, so one behavior has two owning C items and can diverge under a later patch. | Fold C-52 into C-43 or make C-52 own a distinct field. |
| SP-5 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:84` (C-41) | The "byte-identical or regenerated only by `brain79_session_commit` for the ADR-026 and ADR-019 writes" exception mixes scopes: it is undefined for the non-wiki files in the same list (`pyproject.toml`, `AGENTS.md`, `src/brain79/**`), and "`INDEX.md` files" does not say whether nested hierarchical indexes are excluded. | Split the wiki-regeneration exception from the byte-identity list and name the exact excluded index paths. |
| SP-6 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:96` (C-53) | In capture-file mode there is no "pytest run" whose exit code the script can consult, so "exit nonzero when the pytest run exits nonzero" is undefined for a file input. | Define the file-mode exit rule (thresholds and parse failure only). |
| SP-7 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:98` (C-55), `:138-141` (AC-8) | C-55 pins the literal `superseded` in ADR-026 although C-6/C-7 only require a supersession table and never that word; AC-8 verifies C-55 by inspection while C-55 is a grep procedure. | Drop the arbitrary literal or state it in C-6, and make AC-8's Test ref the grep command. |
| SP-8 | minor | pre-existing | `specs/evidence/2026-12-spec-contract-reconciliation/dossier.md` (constants ledger) | The ledger's total-formula row has an empty grep-hit cell, and the permitted-subdir row still lists only `specs/archive/legacy/` although C-39 pins three substrings. | Refresh the two ledger rows. |

## Summary

Eight findings on the snapshot-diff hunks: 0 blockers, 3 majors (6 credits), 5 minors. The pass-2 fixes closed the C-22 over-broadening, the C-43 ordering impossibility, the xfail/xpass thresholds, the C-23 value edge, the literal dossier paths, the docstring wording, the roadmap freeze, and the C-49 evidence case. The remaining majors are a malformed AC-5 node id, an untested `specs/archive` non-directory case, and an untested totals-script capture/format/failure path.

CHANGES
