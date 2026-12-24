# Review round 15 (savant): Amendment 6 scoped round

- **Spec**: SPEC-202612-product-governance-mechanisms
- **Model**: opencode-go/subq-savant-1.4-free, effort high
- **Scope**: only the Amendment 6 change: `specs/2026-12-product-governance-mechanisms.md` diffed against `specs/evidence/2026-12-product-governance-mechanisms/contract-snapshot-amendment6.md` (C-42 line only) plus the dossier Amendment 6 row.
- **Budget**: 6 (blocker 4, major 2, minor 0).

## Method

`git merge --ff-only feat/wiki-quality-e3-governance` reported already up to date at `e05701b` (the Amendment 6 commit). `diff -u contract-snapshot-amendment6.md specs/2026-12-product-governance-mechanisms.md` shows exactly one hunk at line 91 (C-42): the brace prefix is factored to `tests/test_{...}.py`, `phase22_fts5_index` and `phase22_perf_budgets` are appended, `(7-point->9-point strings only)` becomes `(9-point strings only)`, and `THE changed paths` becomes `paths`. The brace was expanded programmatically against the filesystem, the two phase22 assertions were located in the tests, the smoke mirror was exercised with the live regex, and the contract was validated with the spec79 validator. Read-only; nothing was edited and nothing was committed.

## Verification

| Check | Result | Witness |
|---|---|---|
| Worktree is at the Amendment 6 commit | pass | `git merge --ff-only feat/wiki-quality-e3-governance` reports "Already up to date"; `git log --oneline -1` is `e05701b docs: Amendment 6 — admit phase22 cache-visibility assertions; dispatch scoped round 15`. |
| Amendment diff is confined to C-42 | pass | One hunk at line 91; every other contract line, including frontmatter, is byte-identical to the snapshot. |
| Dossier Amendment 6 row exists and matches the amendment | pass | `dossier.md:148` names both phase22 files, both assertions (fts5 cache-visibility; perf tracked-tree-clean after the local exclude is removed), C-34 as the superseding behavior, and the scoped round plus re-freeze. |
| `test_phase22_fts5_index` and `test_phase22_perf_budgets` join the superseded-assertion brace list | pass | Expanded brace yields exactly eight names, all existing files: `session_triage_and_handoff_ergonomics`, `phase15_stats`, `project_upgrade_and_doctor`, `phase2_orient_and_graph`, `phase21_product_umbrella`, `cli`, `phase22_fts5_index`, `phase22_perf_budgets`. |
| The two additions are confined to inverting cache-visibility assertions C-34 supersedes | pass in substance | C-34 puts `.cache/` in `.brain-79/.gitignore` (`init_project.py:39` tuple plus `sync_wiki_gitignore`), which makes `.brain-79/.cache/` ignored instead of untracked. `tests/test_phase22_fts5_index.py:587` asserts `"?? .brain-79/.cache/fts5.sqlite3" in status`; `tests/test_phase22_perf_budgets.py:229-230` assert the two cache files are in `--untracked-files=all` output after the local exclude is removed at lines 205-208. Both tests already assert the files exist on disk (fts5:568, perf:227), so inverting only the untracked-visibility assertion preserves the derived-state intent. `grep` finds no other untracked-cache assertion in `tests/`. |
| `tests/test_` brace prefix is scope-neutral | pass | `tests/test_{a,b}.py` expands to the same `tests/test_a.py`, `tests/test_b.py` as the snapshot's `tests/{test_a,test_b}.py`; no name changed and no new pattern kind is introduced. |
| `paths SHALL` is scope-neutral | pass | Only the article phrase `THE changed paths` is dropped; the `WHEN diffed from 8c700af` condition and `SHALL be confined to` are intact. |
| `9-point` parenthetical is scope-neutral in effect | pass, note | The two files contain exactly one 7-point/9-point string each (`dispatch.py:896`, `__main__.py:84`), and `git diff 8c700af` on them is exactly the two 7-point-to-9-point conversions. Under either wording the admitted edit is the same two strings; the old `7-point->` side only ruled out adding a brand-new 9-point string elsewhere, a hypothetical with no current-diff witness. Recorded, not counted. |
| 160-line cap | pass | 152 lines. |
| 24000-char cap | pass, tight | Validator char count 23962 (38 chars of headroom); the C-42 line is 973 chars, under the 1000-char line cap. |
| Validator | pass (expected noise only) | Exit 1 solely on `frozen_sha256: hash mismatch (declared 17567aae... != canonical 8716e06f...)`, expected until re-freeze; the only other output is the uncounted density advisory (23962 chars, 152 lines). |
| smoke.sh C-42 mirror | fail | The e2s3_ac11 allowlist regex does not admit the two newly admitted test files; see F-1. |

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| F-1 | major | introduced-by Amendment 6 | `smoke.sh:2361` (e2s3_ac11 allowlist) vs `specs/2026-12-product-governance-mechanisms.md:91` (C-42) | The e2s3_ac11 regex mirrors C-42's path list but still stops at the six pre-Amendment-6 test files (`...test_phase21_product_umbrella\|test_cli)\.py$`). Piping `tests/test_phase22_fts5_index.py` and `tests/test_phase22_perf_budgets.py` through the live `grep -Ev` yields both as disallowed. The S3 candidate must edit both files to invert the C-34-superseded assertions, so `e2s3_ac11_disallowed` becomes non-empty and the check records fail at the S3 smoke gate (the same check ran at S1, per the dossier Amendment 2 notes). C-43 repair (3) already defines the e2s3_ac11 line as re-anchored "with the C-42 allowlist", so the re-sync is authorized but unrecorded. | Re-sync the e2s3_ac11 allowlist regex in `smoke.sh:2361` to the amended C-42 (add `test_phase22_fts5_index` and `test_phase22_perf_budgets`, check tag and description verbatim) and name that re-sync in the dossier Amendment 6 row, as the Amendment 5 row did. |

The C-42 line itself is well formed: the brace expands to exactly the eight intended existing files, the two phase22 admissions are genuinely superseded by C-34, the trims are scope-neutral in effect, and the caps fit. One major remains: the stale smoke allowlist mirror, which will fail the S3 gate once the admitted test edits land.

CHANGES
