# Adversarial review round 12 (confirmatory scoped Amendment 4) — SPEC-202612-product-governance-mechanisms

Reviewer: pi/opencode-go/deepseek-v4.1-flash@high. Restricted scope: only the round-11 patch (`68b8042`) — the dossier Amendment 4 row revision, the round-11 ledger row, and the round-11 ledger note — plus the spec `adversarial.rounds` bump. Base merge precondition satisfied via `git merge --ff-only feat/wiki-quality-e3-governance` (fast-forwarded to `68b8042`). The `frozen_sha256` mismatch is expected until re-freeze and is not counted.

## Verification

1. **Patched scope.** `git diff f8636c9..68b8042` changes only `adversarial.rounds` (10 -> 11) in the spec and the dossier Amendment 4 row plus round-11 ledger row/note; the remaining files are round-11/12 evidence and dispatch artifacts. C-42 contract text is byte-identical to `f8636c9`; the only contract-file change in this patch is the rounds counter.
2. **Both phase21 failures named.** The revised Amendment 4 row names both F-1-superseded fixtures in `tests/test_phase21_product_umbrella.py`: the ac3 completion (`test_ac3_severity_optin_and_invalid_schema`, adding `coverage_exclude: []`) and the ac6 second-run idempotence fixture/assertion (`test_ac6_migrate_downgrade_primary_and_idempotence`). Witness under the fix-s2-c1 F-1 `sync_schema_file` diff in the `wiki-quality-e3` worktree: `PYTHONPATH=.../wiki-quality-e3/src uv run --no-sync pytest -q -p no:cacheprovider tests/test_phase21_product_umbrella.py` -> 2 failed, 12 passed, failing exactly at ac3 line 703 (`assert updated is False`) and ac6 line 1114 (`assert "## Changes (0)" in second`; second migrate reports `SCHEMA.md: filled missing canonical SCHEMA.md keys`).
3. **Minimal-v3 failure stays an F-1 code fix.** The row explicitly does not admit `tests/test_handoff_removal.py::test_migrate_minimal_v3_no_key_synthesis` and keeps it as an F-1 code fix (no canonical fill on the minimal v3-derived schema path). Witness: the same F-1 `PYTHONPATH` run of that test fails at line 1023 because the second migrate fills canonical keys into the minimal v4 schema. `test_handoff_removal.py` is not in C-42's test brace list, so no new path is admitted.
4. **No new path admitted.** C-42 still admits only `superseded-assertion edits in tests/{test_session_triage_and_handoff_ergonomics,test_phase15_stats,test_project_upgrade_and_doctor,test_phase2_orient_and_graph,test_phase21_product_umbrella}.py`; the dossier row adds no path beyond that file.
5. **Ledger row consistent.** The round-11 row records `CHANGES`, 0 blockers, 1 major, 0 minors, 2 credits, budget cell 10 (validator-required for pass-1 rows), disposition `PATCH(C-42)`; the round-11 note matches the deepseek major and savant PASS. Validator exits 0 reporting only the expected `last ledger verdict is not PASS`, `frozen_sha256` mismatch, and density advisory (23937 chars, 152 lines, within caps).

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| — | — | — | — | No defect in the scoped round-11 patch lines; dossier scope matches the admitted repair surface and C-42 text is unchanged. | — |

PASS
