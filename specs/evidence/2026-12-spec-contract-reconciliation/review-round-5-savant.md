# Adversarial review round 5 (fresh cycle, pass 1 of 2) — SPEC-202612-spec-contract-reconciliation

- Reviewer model: opencode-go/subq-savant-1.4-free, effort high.
- Protocol: spec79 schema 2, fresh cycle pass 1 of 2, budget 10 credits (blocker 4, major 2, minor 0).
- Blind to the author session. No spec or product code was edited; this report is the only write.
- Worktree updated with `git merge --ff-only feat/wiki-quality-e1-spec-contract` to `18723c9`.
- Scope: the full contract (49 C items, 13 ACs), every `context_refs` path, and the dossier at `specs/evidence/2026-12-spec-contract-reconciliation/dossier.md`.
- Credits spent: 2 majors x 2 = 4. Budget 10 not exceeded.

## Verification performed

- All `context_refs` exist: `docs/wiki-quality-plan-implementation.md`, `docs/wiki-quality-audit-2026-12.md`, the four `.brain-79/decisions/adr-0*.md` files, `tests/test_specs_governance.py`.
- ADR-019 locators re-checked with `nl -ba`: 61, 68, 69, 70, 71-72, 73, 83, 84, 85 all match C-7.
- `tests/test_specs_governance.py:145` is the schema-2 detection comparison; a missing marker reads as schema 1.
- Active specs at the stage base `26798d2`: `specs/2026-12-opencode-mcp-harness.md` (no marker) and `specs/2026-12-phase-20-pypi-distribution.md` (`spec_schema: 1`, frozen at line 47). C-40 names both.
- `specs/archive/2026-12-remove-handoff-feature.md:9` points at the archive bundle dossier, which exists and satisfies C-26; the active dossier at `specs/evidence/2026-12-spec-contract-reconciliation/dossier.md` exists and satisfies C-24/C-25.
- `scripts/check_test_totals.sh` does not exist in the tree; it is a named deliverable of C-45 and is assigned to S3.
- `bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-spec-contract-reconciliation.md --specs-root specs` exits 0 with a contract-density advisory (18165 chars, 158 lines).
- `tests/test_public_readiness.py::test_no_owner_absolute_paths_in_tree` no longer finds an owner absolute home path in the tracked contract.
- `.brain-79/SCHEMA.md:99` requires exactly `## Status`, `## Context`, `## Decision`, `## Consequences` for `decision`, matching C-1.
- `.brain-79/architecture/roadmap-industrial-scale.md:48` is the roadmap authoring sentence named by C-13; `AGENTS.md:52` and `CLAUDE.md:19` are the Project-notes pointers.
- No banned-unless-defined word appears in the contract.
- Every C-1..C-49 is verified by exactly one AC, and every AC is assigned to exactly one slice (S1: AC-1,2,3,11,12; S2: AC-4..10; S3: AC-13).

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-1 | major | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:95` (C-49), `:123-125` (AC-5) | AC-5 claims to verify C-49 but cites only `test_governance_rejects_stray_file_under_evidence` and `test_validate_specs_directory_detects_duplicates_and_illegal_subdirs`; neither creates a non-directory `specs/evidence`, and C-49 names no test of its own (unlike C-48, which got `test_governance_rejects_missing_archived_dossier_file`). Witness: `specs/evidence` as a regular file -> reading1 (C-49: validator must error) error != reading2 (AC-5's cited tests, which never build that fixture) no error; deciding test: none. | Name a test that asserts C-49 (extend `test_validate_specs_directory_detects_duplicates_and_illegal_subdirs` and say so, or add `test_governance_rejects_evidence_file`), and cite it in AC-5. |
| SP-2 | major | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:91-92` (C-45, C-46), `:155-158` (AC-13) | AC-13 verifies C-45/C-46 only by running `bash scripts/check_test_totals.sh` on the current green suite. The script's pinned stdout format (`total=... passed=... failed=... skipped=... xfailed=... xpassed=... errors=...`) and its nonzero exit on a threshold failure are never exercised; a script that prints a different order or always exits 0 passes AC-13. Witness: script prints `passed=<N> total=<N>` but exits 0 -> reading1 (C-45 exact format) fail != reading2 (AC-13 runs the script, exit 0) pass; deciding test: none. | Add negative tests for the script (a capture with a failing threshold exits nonzero; stdout matches the pinned format) and cite them in AC-13, or pin a test that parses the script output. |
| SP-3 | minor | pre-existing | `specs/evidence/2026-12-spec-contract-reconciliation/dossier.md` (Baseline line, Risks, constants ledger) | The dossier lags the contract: the Baseline line says 155 lines / 47 items while the spec is 158 lines / 49 items; the baseline paragraph still says "C-11 rests on a disjoint `applies_to` set" (version governance is C-42); the totals risk and constants-ledger base counts omit xfailed/xpassed/errors; the C-46 rows cite spec line 91 while C-46 is line 92; the permitted-subdir row lists only `specs/archive/legacy/` although C-39 pins three substrings. | Refresh the dossier cross-references, Baseline line, and constants ledger after this cycle's patches. |
| SP-4 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:68` (C-22) | C-22 covers a top-level non-`archive`/`evidence` directory, and C-49 covers a non-directory `specs/evidence`, but a non-directory `specs/archive` is silently accepted: the archive scan is skipped when `archive_dir.is_dir()` is false. | Extend C-49 (or C-22) to a non-directory `specs/archive`. |
| SP-5 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:69` (C-23) | "lacks a `dossier` frontmatter field" does not define `dossier:` with an empty value, `dossier: null`, or a YAML list; C-24/C-26 assume a string. | Pin the treatment of empty, null, and non-string values. |
| SP-6 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:93` (C-47) | The command's default `$HOME/.agents/skills/spec79` is machine-local; `SPEC79_SKILL_DIR` is the only override and is not documented outside the command text. | Document the required environment variable or resolve the skill directory from repository/CI configuration. |
| SP-7 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:91` (C-45) | The script's behavior when the pytest summary line is absent or unparseable (crash, interrupt, collection abort) is not defined; only "pytest run exits nonzero" is mentioned. | Pin the no-summary behavior (exit nonzero without printing fabricated counts). |
| SP-8 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:83-84` (C-37, C-38) | "name ADR-026 as co-governing contract beside ADR-019" pins no wording, so two implementers write different docstrings that both satisfy an inspector. | Pin the required sentence or a mandatory substring set. |
| SP-9 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:56` (C-10) | "after an adversarial pass" is not defined: pass 1, pass 2, or any pass with a verdict? The approval mechanism replacement depends on it. | Define the required pass outcome (for example, both reviewers dispatched and at least one verdict recorded). |

## Summary

Nine findings on the full contract: 0 blockers, 2 majors (4 credits), 7 minors. The contract is now internally consistent on schema-2/schema-1 scoping, ADR-019 locators, the stage base, the pinned byte-identical surfaces, and the totals formula. The two majors are verification gaps: C-49 has no test despite AC-5 claiming it, and the totals script's pinned output and failure exit are never exercised negatively.

CHANGES
