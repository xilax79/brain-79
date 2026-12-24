# Adversarial review round 3 (pass 2 of 2) — SPEC-202612-spec-contract-reconciliation

- Reviewer model: opencode-go/subq-savant-1.4-free, effort high.
- Protocol: spec79 schema 2, priced pass 2 of 2, budget 6 credits (blocker 4, major 2, minor 0).
- Blind to the author session. No spec or product code was edited; this report is the only write.
- Worktree updated with `git merge --ff-only feat/wiki-quality-e1-spec-contract` to `4a448ba`.
- Scope restriction honoured: only hunks changed since `specs/evidence/2026-12-spec-contract-reconciliation/contract-snapshot-pass1.md` were reviewed (diff of the snapshot against the current spec), plus the dossier ledger context.
- Credits spent: 1 blocker x 4 + 1 major x 2 = 6. Budget not exceeded.

## Verification performed

- Snapshot diff reviewed hunk by hunk (`diff -u contract-snapshot-pass1.md specs/2026-12-spec-contract-reconciliation.md`).
- Changed path:line claims checked against current files: ADR-019 lines 61, 68, 69, 70, 71-72, 73, 83, 84, 85; `tests/test_specs_governance.py` schema-2 detection at line 145; `specs/archive/2026-12-remove-handoff-feature.md:9` dossier pointer and its existing file; `specs/evidence/2026-12-spec-contract-reconciliation/dossier.md`; `.brain-79/architecture/roadmap-industrial-scale.md:48` (the roadmap authoring sentence named by C-13).
- The spec79 validator (`validate_spec.sh specs/2026-12-spec-contract-reconciliation.md --specs-root specs`) exits 0 today with a contract-density advisory.
- `tests/test_public_readiness.py::test_no_owner_absolute_paths_in_tree` scans every tracked file from `git ls-files` for the owner home prefix; the reviewed spec is tracked and now contains that prefix.

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-1 | blocker | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:26` (verification_commands), `:92` (C-47), `:155` (AC-13 Test ref) | The changed text pins `bash /Users/<owner>/.agents/skills/spec79/scripts/validate_spec.sh ...` with the owner absolute home path in three places. The spec is a tracked file, so `tests/test_public_readiness.py::test_no_owner_absolute_paths_in_tree` will list it as an offender and fail, which makes C-44 (public-readiness tests exit 0) unsatisfiable. The path is also machine-specific and violates the repository rule against absolute owner paths. | Use a repo-relative or PATH-resolved command (for example `bash "$(command -v validate_spec.sh)" ...` or a documented `spec79` entry point), and update verification_commands, C-47, AC-13, and the dossier constants ledger together. |
| SP-2 | major | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:90-91` (C-45, C-46) | C-45 says to compute `total = passed + failed + skipped` from `test_counts.sh` fields, but that script leaves `failed=-1` when the pytest summary has no failed token (a green run) and its own `total` field is then `passed + skipped`. On the pinned base capture (1028 passed, 20 skipped) C-45 yields 1028 + (-1) + 20 = 1047, below C-46's `total >= 1048`, while C-46 asserts the base total is 1048. Witness: stage-base capture `1028 passed, 20 skipped` -> test_counts fields passed=1028 failed=-1 skipped=20 -> reading1 (C-45 literal total = passed+failed+skipped = 1047) fail != reading2 (test_counts TOTAL field = passed+skipped = 1048) pass; deciding test: none. | Define `failed` as 0 when the field is the -1 sentinel (or require `failed <= 0`), and align C-45's total formula with the `test_counts.sh` TOTAL field. |
| SP-3 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:88` (C-43) | "THE squad state file" is not a defined artifact or path; squad79 state is a directory of files, so two implementers can record provenance in different places. | Name the exact state file and the exact provenance fields. |
| SP-4 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:143-147` (AC-6) covering `:71` (C-27) | AC-6 claims C-27 (archived dossier path resolves) but its cited tests cover wrong archived path (C-35) and active missing file (C-32); an archived spec with the correct C-26 path but a missing file is untested. | Add a missing-archived-dossier test or cite one. |
| SP-5 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:59` (C-22) | C-22 covers top-level directories only; a regular file named `specs/evidence` (not an entry under it) is covered by no C item. | Extend C-22 or C-21 to a non-directory `specs/evidence`. |
| SP-6 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:53` (C-13) | C-13 says the roadmap authoring sentence (`.brain-79/architecture/roadmap-industrial-scale.md:48`) remains a legacy pointer, but no C item freezes that file (C-41 covers AGENTS.md, CLAUDE.md, version files and templates only), so editing it would not fail the contract. | Add the roadmap file to C-41 or drop the claim from C-13. |
| SP-7 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:91` (C-46) | The absolute base counts are environment-specific; the dossier itself records a different environment (1045 passed, 3 skipped at `1cd400f`), and the contract does not say what to do when the same-environment base differs. | State that the parenthetical is the measurement for this stage environment, or make the thresholds relative to the measured base. |

## Summary

Seven findings on the changed hunks: 1 blocker (the owner absolute path now embedded in the tracked contract, which breaks the public-readiness gate C-44), 1 major (the `failed=-1` sentinel makes the C-45/C-46 base capture fall below its own pinned threshold), and 5 minors. The pass-2 patch did close the earlier full-suite-exit, line-84 disposition, non-goal coverage and dossier-location findings, but the absolute path and the count sentinel still block a clean verdict.

CHANGES
