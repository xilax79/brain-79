# Adversarial review round 7 (fresh cycle, confirmatory pass 2) — SPEC-202612-spec-contract-reconciliation

- Reviewer model: opencode-go/subq-savant-1.4-free, effort high.
- Protocol: spec79 schema 2, fresh cycle confirmatory pass 2, budget 6 credits (blocker 4, major 2, minor 0).
- Blind to the author session. No spec or product code was edited; this report is the only write.
- Worktree updated with `git merge --ff-only feat/wiki-quality-e1-spec-contract` to `dd1472e`.
- Scope restriction honoured: only the hunks changed by the pass-2 fixes were reviewed, diffing the coordinator worktree's untracked `.squad/e1-spec-review/contract-snapshot-cycle2-pass2.md` against the current spec, plus the dossier ledger context.
- Credits spent: 2 majors x 2 = 4. Budget 6 not exceeded.

## Verification performed

- Snapshot diff reviewed hunk by hunk; the changed lines are C-7, C-41, C-43, C-53, C-54, AC-5, AC-8, AC-12 and the `rounds` counter.
- Changed path claims checked: the AC-5 node id now resolves to `tests/test_specs_governance.py::test_validate_specs_directory_detects_duplicates_and_illegal_subdirs` (defined at `tests/test_specs_governance.py:609`); ADR-019 locators 61, 68, 69, 70, 71-72, 73, 83, 84, 85 still match C-7; the dossier constants ledger was checked against the current line numbers.
- `bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-spec-contract-reconciliation.md --specs-root specs` exits 0 with a density advisory (157 lines, 20222 chars).
- Every C-1..C-55 is verified by exactly one AC, and every AC is assigned to exactly one slice.

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-1 | major | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:157` (AC-12 Test ref) | The new negative check is `bash scripts/check_test_totals.sh /tmp/failing-capture.log (QA-fabricated capture violating C-46; expect nonzero exit)`. The parenthetical is shell syntax, so the literal command is a syntax error; `/tmp` is an OS-specific absolute path; the capture file is untracked and its content is not pinned; and if the file is absent the no-summary branch already exits nonzero, so the threshold branch is not verified at all. Witness: `/tmp/failing-capture.log` containing `1032 passed, 20 skipped` (all thresholds pass) -> reading1 (C-53) exit 0 != reading2 (AC-12 annotation "expect nonzero exit") exit 1; deciding test: none. | Put the annotation outside the command, use a repo-relative fixture capture with pinned content, and assert both its counts line and its exit code. |
| SP-2 | major | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:96` (C-53), `:157` (AC-12) | C-53 pins the exact stdout format `total=<N> passed=<N> failed=<N> skipped=<N> xfailed=<N> xpassed=<N> errors=<N>`, but AC-12 observes only exit codes (`bash scripts/check_test_totals.sh` and the capture run); no command parses or asserts the printed line. Witness: script prints `passed=<N> total=<N>` but exits 0 -> reading1 (C-53 exact format) fail != reading2 (AC-12 exit-code observation) pass; deciding test: none. | Add an AC command that asserts the exact counts line (for example capture stdout and compare it) or a test that parses the output. |
| SP-3 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:138-141` (AC-8) | AC-8 declares `Method: inspection` but its Test ref is a list of `grep -c` commands, so the method and the evidence disagree. | Change the Method to `test`, or express the checks as inspection steps. |
| SP-4 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:62` (C-19) | The predicate lowercases status but does not strip it, while the current validator compares `str(...).strip().lower()`; a whitespace-padded status matches the validator but not C-19. | Pin `strip().lower()` or state that the raw frontmatter value must be lowercase with no surrounding whitespace. |
| SP-5 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:50` (C-7), `:98` (C-55) | "under a table heading containing the word `superseded`" does not say whether the H2 heading or the Markdown table header row counts; C-55's file-wide `grep -ci` makes either pass, so the two requirements do not agree on the observable. | Name the exact heading text or the exact table header cell. |
| SP-6 | minor | pre-existing | `specs/evidence/2026-12-spec-contract-reconciliation/dossier.md` (constants ledger) | The permitted-subdir row still lists only `specs/archive/legacy/` although C-39 pins three substrings, and other rows carry stale line hits after the renumbering. | Regenerate the constants ledger from the current contract. |
| SP-7 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:12-17` (context_refs) | `docs/wiki-quality-audit-2026-12.md` and `adr-025-session-transition-feature-removal.md` were dropped, but the dossier still grounds the scoped-supersession pattern in ADR-024 under ADR-025 and the audit's H-02 finding. | Keep the references, or rewrite the dossier rationale without them. |

## Summary

Seven findings on the pass-2 hunks: 0 blockers, 2 majors (4 credits), 5 minors. The patch fixed the malformed AC-5 node id, the untested `specs/archive` case, the C-41 scope split, the C-43/C-52 duplication, the capture-mode exit rules, the docstring phrase and the grep-based AC-8. The remaining majors are both in AC-12: its new negative capture check is non-executable, unpinned and can pass without testing a threshold, and the exact C-53 counts format is still never asserted.

CHANGES
