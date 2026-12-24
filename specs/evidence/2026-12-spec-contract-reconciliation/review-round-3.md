# Review round 3 — SPEC-202612-spec-contract-reconciliation

- **Reviewer**: pi/opencode-go/deepseek-v4.1-flash@high
- **Pass**: 2 of 2 (budget 6 credits)
- **Scope**: lines changed since `specs/evidence/2026-12-spec-contract-reconciliation/contract-snapshot-pass1.md`, plus dossier ledger context
- **Worktree**: fast-forwarded to `4a448ba`; spec matches `feat/wiki-quality-e1-spec-contract`
- **Credits**: 6/6 (blockers 1, majors 1, minors 1)

## Findings

| Id | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-1 | blocker | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:26,92,155`; `specs/evidence/2026-12-spec-contract-reconciliation/contract-snapshot-pass2.md:26` | The changed contract freezes `bash /Users/<owner>/.agents/skills/spec79/scripts/validate_spec.sh ...` as an absolute owner path in `verification_commands`, C-47, and AC-13's Test ref. `tests/test_public_readiness.py::test_no_owner_absolute_paths_in_tree` scans `git ls-files` and rejects any tracked file containing `/Users/<owner>`; running `uv run pytest -q tests/test_public_readiness.py` fails naming `specs/2026-12-spec-contract-reconciliation.md` and `specs/evidence/2026-12-spec-contract-reconciliation/contract-snapshot-pass2.md`. The command also does not exist in a clean clone or CI. Witness: candidate at `4a448ba` -> reading1 C-44/C-47 expects frozen battery and validator command to exit 0 != reading2 C-44's public-readiness test exits 1 and the absolute command path is absent on other hosts; deciding test: `tests/test_public_readiness.py::test_no_owner_absolute_paths_in_tree` | Replace every `/Users/<owner>/...` command with a portable repository-relative or documented environment-resolved invocation (for example a checked-in wrapper under `scripts/` or an explicit skill-relative resolution), and remove the absolute owner path from tracked evidence such as `contract-snapshot-pass2.md` so the public-readiness test passes. |
| SP-2 | major | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:19-26,89-92,152-155` | C-45 and C-46 require an unnamed evaluator to compute `total = passed + failed + skipped` from squad79 `test_counts.sh` over a coordinator-run capture and enforce `total >= 1048`, `skipped <= 20`, `failed = 0`, but `verification_commands` freezes no `test_counts.sh` invocation or threshold-check command, and AC-13's Test ref lists only pytest, lint, ci-check, and the validator. `uv run pytest -q` exits 0 for any passing suite regardless of the total/skipped thresholds, and `test_counts.sh` itself ignores xfailed outcomes that C-45's formula also omits. Witness: candidate with `1027 passed, 20 skipped, 0 failed` -> reading1 all AC-13 Test ref commands exit 0 (C-44 passes) != reading2 C-46 fails because `total = 1047 < 1048`; deciding test: none | Name the concrete evaluator command/script and its parsing rules (including xfailed/error outcomes), add its invocation and threshold assertion to `verification_commands` and AC-13's Test ref, or move the total/skipped rule into an executable check that exits nonzero on violation. |
| SP-3 | minor | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:56-57` | C-11 and C-12 use the banned-unless-defined word `valid` in `valid Method: values` without defining the accepted set in the contract. | Replace `valid Method: values` with the explicit enum `test`, `inspection`, `demo`, `ci`. |

Credits: 6/6

CHANGES
