# Review round 4 — SPEC-202612-spec-contract-reconciliation

- **Reviewer**: pi/opencode-go/deepseek-v4.1-flash@high
- **Pass**: confirmatory pass 2 (budget 6 credits)
- **Worktree**: fast-forwarded to `69194f9`; spec matches `feat/wiki-quality-e1-spec-contract`
- **Scope**: diff of `/Users/<owner>/orca/workspaces/brain-79/wiki-quality-e1/.squad/e1-spec-review/contract-snapshot-pass2.md` against `specs/2026-12-spec-contract-reconciliation.md`, plus dossier ledger context
- **Credits**: 6/6 (blockers 1, majors 1, minors 0)

## Findings

| Id | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-1 | blocker | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:68` | The pass-2 change broadened C-22 from top-level directories to every top-level entry directly under `specs/` that is neither `archive` nor `evidence`, so it now requires errors naming every active spec file and `TEMPLATE.md` at the specs root (`specs/2026-12-spec-contract-reconciliation.md`, `specs/2026-12-phase-20-pypi-distribution.md`, `specs/2026-12-opencode-mcp-harness.md`, `specs/TEMPLATE.md`) and contradicts C-19/C-29, which require an active `specs/*.md` file to exist beside its accepted evidence directory with an empty error list. Witness: temporary specs tree with `specs/2026-12-sample.md` and `specs/evidence/2026-12-sample/` -> reading1 C-22 reports an error naming `2026-12-sample.md` (not `archive`/`evidence`) != reading2 C-29 requires an empty error list; deciding test: `tests/test_specs_governance.py::test_governance_allows_evidence_dir_for_active_schema2_spec` | Restore C-22 to reject only top-level directories other than `archive` and `evidence` (or explicitly exempt regular `specs/*.md` specification files and `TEMPLATE.md`), and add the matching non-directory/edge rule only if needed by C-21. |
| SP-2 | major | pre-existing | `specs/2026-12-spec-contract-reconciliation.md:89` | C-43 requires the squad coordinator to record the commit SHA, session-commit outcome, and articles written in `.squad/<run-dir>/state.md` `before the git commit lands`, but a new commit's SHA is derived from the commit object and does not exist until the commit is created. The placeholder `<run-dir>` is also not defined in the contract. Witness: a `.brain-79/` change about to be committed -> reading1 records the parent HEAD SHA before the commit exists (not the commit SHA) != reading2 records the new commit SHA only after the commit exists (violating `before the git commit lands`); deciding test: none | Change the timing to record the new commit SHA immediately after the commit lands (with transaction outcome and articles written), and pin the resolved state file path (the repo already uses `.squad/<SLUG>/state.md` per the squad skill). |

Credits: 6/6

CHANGES
