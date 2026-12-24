# Adversarial review round 4 (confirmatory pass 2) — SPEC-202612-spec-contract-reconciliation

- Reviewer model: opencode-go/subq-savant-1.4-free, effort high.
- Protocol: spec79 schema 2, confirmatory pass 2, budget 6 credits (blocker 4, major 2, minor 0).
- Blind to the author session. No spec or product code was edited; this report is the only write.
- Worktree updated with `git merge --ff-only feat/wiki-quality-e1-spec-contract` to `69194f9`.
- Scope restriction honoured: only the hunks changed by the pass-2 fixes were reviewed, diffing the coordinator worktree's untracked `.squad/e1-spec-review/contract-snapshot-pass2.md` against the current spec, plus the dossier ledger context.
- Credits spent: 3 majors x 2 = 6. Budget not exceeded.

## Verification performed

- Diffed the untracked pass-2 snapshot against the current contract.
- Checked changed path:line claims against current files: ADR-019 lines 61, 68, 69, 70, 71-72, 73, 83, 84, 85; `tests/test_specs_governance.py` line 145; `specs/archive/2026-12-remove-handoff-feature.md:9` and its dossier file; `specs/evidence/2026-12-spec-contract-reconciliation/dossier.md`; `.brain-79/architecture/roadmap-industrial-scale.md:48`.
- Confirmed the owner absolute path is gone from the tracked contract; the validator command now resolves through `SPEC79_SKILL_DIR` with a `$HOME` default.
- Confirmed `scripts/check_test_totals.sh` is a named deliverable of C-45, not an existing file.
- Read the squad79 state contract: the coordinator-owned state file is `.squad/<SLUG>/state.md` with a gate and pause log.

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-1 | major | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:68` (C-22) | The pass-2 fix changed "top-level directory" to "top-level entry", but `specs/TEMPLATE.md` and every `specs/*.md` specification are top-level entries that are neither the `archive` directory nor an `evidence` directory. Read literally, the rule errors on every spec file; read as a directory check (the current function's behavior), it does not. Witness: `specs/TEMPLATE.md` -> reading1 (entry = every filesystem entry) error != reading2 (entry = directory, as `validate_specs_directory` does today) no error; deciding test: `tests/test_specs_governance.py::test_repository_specs_comply_with_adr_019`. | Say "top-level directory" again and add a separate clause for a non-directory `specs/evidence` (the original edge case), or enumerate the permitted top-level entries explicitly. |
| SP-2 | major | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:89` (C-43) | C-43 requires the gate log to record the commit SHA "before the git commit lands", which is impossible: the SHA exists only after the commit object is created. It also leaves `<run-dir>` undefined relative to the squad79 `.squad/<SLUG>/state.md` convention. Witness: implementation records the provenance after committing -> reading1 (literal "before the git commit lands") fail != reading2 (all three provenance fields present, including the SHA) pass; deciding test: none. | Record the pre-commit fields (session-commit outcome, articles written) before the commit and the commit SHA immediately after, or drop the SHA from the pre-commit requirement; name the state file as `.squad/<SLUG>/state.md`. |
| SP-3 | major | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:91-92` (C-45, C-46) | `total` is the sum of passed, failed, skipped, xfailed, xpassed, and errors, but the thresholds only bound total, skipped, failed, and errors. A previously passing test marked xfail keeps the total unchanged and passes every threshold. Witness: base capture `1028 passed, 20 skipped` (total 1048); candidate capture `1027 passed, 20 skipped, 1 xfailed` (total 1048, skipped 20, failed 0, errors 0) -> reading1 (C-45/C-46 as written) pass != reading2 (one test regressed to xfail) fail; deciding test: none. | Add `xfailed <= 0` (or the stage-base value) and `xpassed = 0` to C-46. |
| SP-4 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:27` (verification_commands), `:93` (C-47) | The command now depends on a per-user skill install at `$HOME/.agents/skills/spec79`; the `SPEC79_SKILL_DIR` override exists, but the default is not portable across machines or CI. | Document the required environment variable or resolve the skill directory through the repository/CI configuration. |
| SP-5 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:91-92` (C-45, C-46) | The base measurement is pinned as 1048 total but the base xfailed and xpassed counts are not stated; under C-45's six-count total they must both be 0 for 1048 to hold, and no test currently uses xfail. | Record the base xfailed/xpassed counts explicitly (0 and 0). |
| SP-6 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:105-108` (Execution slices) | `scripts/check_test_totals.sh` is a new deliverable verified by AC-13 in S3, but no slice scope names its creation; S3 is described only as the frozen battery. | Add the script to S3's scope (or to S2's). |

## Summary

Six findings on the pass-2 hunks: 0 blockers, 3 majors (6 credits), 3 minors. The pass-2 fixes closed the absolute-path blocker, the count-sentinel contradiction, the archived-dossier test gap, the top-level non-directory edge, and the roadmap freeze. The remaining majors are the "top-level entry" over-broadening in C-22, the impossible pre-commit SHA record in C-43, and the unconstrained xfail/xpass counts that let a regression through C-45/C-46.

CHANGES
