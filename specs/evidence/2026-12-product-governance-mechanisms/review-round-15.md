# Adversarial review round 15 (scoped Amendment 6) — SPEC-202612-product-governance-mechanisms

Reviewer: pi/opencode-go/deepseek-v4.1-flash@high. Restricted scope: only the Amendment 6 change — `specs/2026-12-product-governance-mechanisms.md` diffed against `specs/evidence/2026-12-product-governance-mechanisms/contract-snapshot-amendment6.md` (C-42 line only) plus the dossier Amendment 6 row. Base precondition satisfied via `git merge --ff-only feat/wiki-quality-e3-governance` (already at `e05701b`). The `frozen_sha256` mismatch is expected until re-freeze and is not counted.

## Verification

1. **Patched scope.** `diff contract-snapshot-amendment6.md specs/2026-12-product-governance-mechanisms.md` shows only the C-42 line (line 91). `git show e05701b --stat` confirms the spec diff is that one line plus the dossier Amendment 6 row, snapshot, and dispatch files. No other contract line changed.
2. **Brace expansion (eight files).** `tests/test_{session_triage_and_handoff_ergonomics,phase15_stats,project_upgrade_and_doctor,phase2_orient_and_graph,phase21_product_umbrella,cli,phase22_fts5_index,phase22_perf_budgets}.py` expands to the six previously admitted files plus `tests/test_phase22_fts5_index.py` and `tests/test_phase22_perf_budgets.py`; all eight exist on disk. The `tests/test_` prefix trim changes no file identity.
3. **Witness (1), fts5 cache-visibility assertion.** `tests/test_phase22_fts5_index.py:585-587` asserts `?? .brain-79/.cache/fts5.sqlite3` appears in `git status --porcelain --untracked-files=all`. C-34 puts `.cache/` in `DERIVED_STATE_GITIGNORE_ENTRIES` and fresh inits include it, so the cache no longer appears untracked; inverting the assertion to file-on-disk plus absent-from-status preserves derived-state intent and the file remains confined to its superseded-assertion edit.
4. **Witness (2), perf-budgets tracked-tree-clean assertion.** `tests/test_phase22_perf_budgets.py:228-230` (inside `test_cache_operations_leave_tracked_tree_clean`) asserts `.brain-79/.cache/content-hashes.json` and `.brain-79/.cache/fts5.sqlite3` appear in untracked status after removing the local `.git/info/exclude` entry. With C-34's committed `.brain-79/.gitignore` `.cache/` entry on fresh init, those files stay ignored; inverting to exists-on-disk plus absent-from-untracked preserves the same intent. Other assertions in the file (`--untracked-files=no`, `.brain-79/.gitignore` byte stability after initial fresh-init sync) are not superseded by C-34.
5. **Confinement of editorial deltas.** The same-line trims (`THE changed paths SHALL` -> `paths SHALL`, `tests/{test_...}` -> `tests/test_{...}`, `(7-point->9-point strings only)` -> `(9-point strings only)`) change no scope: the `WHEN diffed from 8c700af` predicate and the full path enumeration remain, and the dossier Amendment 5 row plus C-31 keep the two help-string files bounded to the 7-point-to-9-point correction. The dossier Amendment 6 row records the brace-list addition as confined to inverting the cache-visibility assertions.
6. **Caps and validator.** Contract is 23,967 bytes / 23,962 validator chars (24,000 cap), 152 lines (160 cap), longest line 973 chars at line 91 (1,000 cap). The validator exits 1 reporting only the expected `frozen_sha256` mismatch and the density advisory; no cap, ledger-shape, or rounds-count violation. `adversarial.rounds: 14` matches the 14 ledger rounds and the last ledger row is PASS.

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| — | — | — | — | No defect in the scoped Amendment 6 lines; both admitted files carry cache-visibility assertions that C-34 supersedes, the brace list expands to the intended eight files, and the same-line trims are scope-neutral. | — |

PASS
