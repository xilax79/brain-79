# Adversarial review round 10 (third cycle, confirmatory pass 2) — SPEC-202612-spec-contract-reconciliation

- Reviewer model: opencode-go/subq-savant-1.4-free, effort high.
- Protocol: spec79 schema 2, third cycle confirmatory pass 2, budget 6 credits (blocker 4, major 2, minor 0).
- Blind to the author session. No spec or product code was edited; this report is the only write.
- Worktree updated with `git merge --ff-only feat/wiki-quality-e1-spec-contract` to `0d096df`.
- Scope restriction honoured: only hunks changed by the third-cycle pass-2 fixes were reviewed, diffing the coordinator worktree's untracked `.squad/e1-spec-review/contract-snapshot-cycle3-pass2.md` against the current spec, plus the dossier ledger and accept-debt context.
- Credits spent: 2 majors x 2 = 4. Budget 6 not exceeded.

## Verification performed

- Snapshot diff reviewed hunk by hunk.
- Changed path claims checked: ADR-019 locators 61, 68, 69, 70, 71-72, 73, 83, 84, 85; `tests/test_specs_governance.py` (line 145 schema-2 detection, line 609 the directory test); active and archived dossier paths; `tests/fixtures/` exists and the capture file is not gitignored; `scripts/check_test_totals.sh` does not exist yet (named deliverable); `scripts/` is not covered by any `applies_to`.
- The spec79 validator exits 0 on this specification (rounds and density advisories only), 0 on `specs/2026-12-phase-20-pypi-distribution.md`, and 1 on `specs/2026-12-opencode-mcp-harness.md` (the recorded accept-debt follow-up).
- Accept-debt decisions from the dossier (AC bundling, validator-clean scope) are not re-opened.

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-1 | major | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:160` (AC-12 Test ref) | The fixture assertion is `test "$(cat /tmp/t.out)"='total=1048 passed=1027 failed=0 skipped=20 xfailed=1 xpassed=0 errors=0'`. With no spaces around `=`, the shell concatenates the two words into a single argument, and one-argument `test` is true whenever that argument is non-empty (it always is, since the expected text is appended). The check therefore passes for any output, including none. Witness: script prints nothing -> reading1 (intended string equality) fail != reading2 (actual one-argument test) pass; deciding test: none. | Add spaces: `test "$(cat /tmp/t.out)" = '...'`. |
| SP-2 | major | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:160` (AC-12 Test ref) | The new segments use `rc=$?;test $rc -ne 0`. This only observes the script status if all `;`-separated segments run in one shell with shared state. The dossier records that each Test ref segment is a separate check but does not say they share a shell; run as separate checks (a fresh shell per segment), `rc=$?` captures 0 and the assertion fails even when the script exited nonzero. Witness: `bash scripts/check_test_totals.sh tests/fixtures/failing_capture.log` exits 1 -> reading1 (one shell) `rc=1`, assertion pass != reading2 (separate check shell) `rc=0`, assertion fail; deciding test: none. | Pin that all segments run in one shell invocation, or replace the pair with a single segment such as `if bash ...; then false; else true; fi`. |
| SP-3 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:140-143` (AC-8), `:98` (C-55) | AC-8 declares `Method: test` but half its Test ref is bare `grep -n` commands, and C-55's `specs/evidence/` and `specs/archive/legacy/` patterns have no direct grep command in AC-8 (they are only implied by the C-57 test). | Add the two missing greps or drop them from C-55, and keep one Method for the AC. |
| SP-4 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:160` (AC-12 Test ref) | The assertions write `/tmp/t.out` and `/tmp/e.out`, OS-specific absolute paths outside the repository, while the product is cross-platform (ADR-014). | Use `mktemp` files or repository-relative paths and clean them up. |
| SP-5 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:88` (C-45) | "executable `scripts/check_test_totals.sh`" pins a POSIX mode bit that is not meaningful on Windows, while the command is invoked through `bash`. | Say the file is invoked as `bash scripts/check_test_totals.sh` instead of requiring the executable bit. |

## Summary

Five findings on the third-cycle pass-2 hunks: 0 blockers, 2 majors (4 credits), 3 minors. The patch fixed the stray comma, the C-41 antecedent, the C-53 decoration branch, the no-summary assertion, and the phase-20 validator run. The two remaining majors are both in AC-12: the output-equality assertion is vacuous because `=` lacks surrounding spaces, and the `rc=$?` assertions depend on an unstated shared-shell execution model.

CHANGES
