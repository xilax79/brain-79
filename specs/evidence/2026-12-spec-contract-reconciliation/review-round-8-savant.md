# Adversarial review round 8 (third cycle, pass 1 of 2) — SPEC-202612-spec-contract-reconciliation

- Reviewer model: opencode-go/subq-savant-1.4-free, effort high.
- Protocol: spec79 schema 2, third cycle pass 1 of 2, budget 10 credits (blocker 4, major 2, minor 0).
- Blind to the author session. No spec or product code was edited; this report is the only write.
- Worktree updated with `git merge --ff-only feat/wiki-quality-e1-spec-contract` to `f2a5108`.
- Scope: the full contract (55 C items, 12 ACs), every `context_refs` path, and the dossier.
- Credits spent: 4 majors x 2 = 8. Budget 10 not exceeded.

## Verification performed

- All `context_refs` exist: `docs/wiki-quality-plan-implementation.md`, `docs/wiki-quality-audit-2026-12.md`, `adr-019`, `adr-025`, `adr-024`, `tests/test_specs_governance.py`.
- ADR-019 locators re-checked with `nl -ba`: 61, 68, 69, 70, 71-72, 73, 83, 84, 85 all match C-7.
- `tests/test_specs_governance.py:145` is the schema-2 detection comparison; a missing marker reads as schema 1.
- Active specs at the stage base `26798d2`: `specs/2026-12-opencode-mcp-harness.md` (no marker) and `specs/2026-12-phase-20-pypi-distribution.md` (`spec_schema: 1`, frozen at line 47). C-40 names both.
- `specs/archive/2026-12-remove-handoff-feature.md:9` points at the archive bundle dossier, which exists and satisfies C-26; the active dossier exists and satisfies C-24/C-25.
- `tests/fixtures/` exists; `tests/fixtures/failing_capture.log` is not ignored by `.gitignore` (`git check-ignore` exits 1).
- `bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-spec-contract-reconciliation.md --specs-root specs` exits 0 (density advisory only, 20222 chars, 157 lines).
- No banned-unless-defined word appears in the contract.
- Every C-1..C-55 is verified by exactly one AC, and every AC is assigned to exactly one slice (S1: AC-1,2,3,10,11; S2: AC-4..9; S3: AC-12).

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-1 | major | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:98` (C-53), `:159` (AC-12) | C-53 requires a nonzero exit when a C-46 threshold fails. The fixture has xfailed=1, so the run must fail, but AC-12 asserts only the stdout string: `test "$(bash scripts/check_test_totals.sh tests/fixtures/failing_capture.log)" = '...'`. Command substitution discards the script's exit status, so a script that prints the correct line and exits 0 passes. Witness: script prints the pinned line but exits 0 -> reading1 (C-53: xfailed=1 fails C-46, must exit nonzero) nonzero != reading2 (AC-12 string test) 0; deciding test: none. | Wrap the call to assert its exit status (for example `if bash ...; then false; else true; fi`), or add a separate command that asserts the nonzero exit. |
| SP-2 | major | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:90` (C-45), `:98` (C-53) | The pinned fixture line is `== 1027 passed, 20 skipped, 1 xfailed in 12.3s ==`, but the script's no-argument mode parses real `uv run pytest -q` output, whose summary is undecorated (`1027 passed, 20 skipped, 1 xfailed in 12.3s`). A parser tuned to the fabricated `== ... ==` fixture can fail on real output while AC-12 still passes. Witness: real summary `1032 passed, 20 skipped in 40.1s` -> reading1 (fixture-tuned parser) no counts/parse failure != reading2 (real-summary parser) `total=1052 passed=1032 failed=0 skipped=20 xfailed=0 xpassed=0 errors=0`; deciding test: none. | Pin the fixture to a real `pytest -q` summary line (no `==` decoration), or add a second fixture for the real quiet format and require both. |
| SP-3 | major | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:98` (C-53), `:159` (AC-12) | C-53 pins the no-summary branch (exit nonzero, print no counts line), but AC-12 has no empty or unparseable capture: the only capture has a summary. An implementation that prints `total=0 ...` and exits 0 on an empty file passes every cited command. Witness: empty capture file -> reading1 (C-53) nonzero and no counts line != reading2 (unverified implementation) 0 with `total=0 ...`; deciding test: none. | Add an AC command over an empty/unparseable capture asserting nonzero exit and empty stdout. |
| SP-4 | major | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:84` (C-39), `:140-143` (AC-8) | C-39 pins the top-level rejection message to contain the offending path and `specs/archive/`, `specs/evidence/`, `specs/archive/legacy/`. AC-8's greps search the whole test file, and the archive-bundle message already contains `specs/archive/legacy/`, so the top-level message can omit it and the grep still passes. Witness: top-level message `Unexpected subdirectory 'specs/drafts/'; only 'specs/archive/' is allowed.` while the test file still contains the bundle message -> reading1 (C-39: missing `specs/evidence/` and `specs/archive/legacy/`) fail != reading2 (AC-8 grep for `specs/archive/legacy/` in the file) pass; deciding test: none. | Assert the three substrings and the offending path against the top-level message itself (a test assertion), not a file-wide grep. |
| SP-5 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:159` (AC-12) | The Test ref is a semicolon chain; executed literally, only the final `test` command's status is the chain's status, so an earlier command failure is masked. | Join the commands with `&&` or state that each is a separate check. |
| SP-6 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:90` (C-45) | C-45 bundles two deliverables (the script behavior and the exact fixture content) in one C item; a failure in either is indistinguishable. | Split the fixture into its own C item. |
| SP-7 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:140-143` (AC-8) | Method is `inspection` while the Test ref is grep commands, and AC-8 includes `grep 'specs/archive/legacy/'` which C-55 does not list. | Align the Method, and either add that pattern to C-55 or drop it from AC-8. |
| SP-8 | minor | pre-existing | `specs/evidence/2026-12-spec-contract-reconciliation/dossier.md:87,90` (constants ledger) | The total-formula row has an empty grep-hit cell, and the permitted-subdir row lists only `specs/archive/legacy/` although C-39 pins three substrings. | Regenerate the ledger rows from the current contract. |
| SP-9 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:86` (C-41) | For `drift.lock` and `_raw/`, "change only through `brain79_session_commit` for the ADR-026 and ADR-019 writes" gives an inspector no way to attribute a diff to a specific write. | Require the state-file provenance (C-52) to name the changed paths, or drop those paths from the exception list. |

## Summary

Nine findings on the full contract: 0 blockers, 4 majors (8 credits), 5 minors. The previous cycle's majors are closed (AC-5 node id, `specs/archive` case, C-41 split, C-43/C-52 duplication, capture-mode exit rules, heading word, grep refs), but AC-12 still verifies only one stdout string: it never asserts the threshold-failure exit, the no-summary branch, or a parser that works on real pytest output, and C-39 is checked only by file-wide greps that another message can satisfy.

CHANGES
