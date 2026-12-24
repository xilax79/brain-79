# Review round 11 (savant): Amendment 4 scoped round

- **Spec**: SPEC-202612-product-governance-mechanisms
- **Model**: opencode-go/subq-savant-1.4-free, effort high
- **Scope**: Amendment 4 patch lines only, diffed against `contract-snapshot-amendment4.md`, plus the dossier Amendment 4 row.
- **Budget**: 6 (blocker 4, major 2, minor 0).

## Method

`git merge --ff-only feat/wiki-quality-e3-governance` reported already up to date on `e3-amend4-rev-savant`. `diff specs/evidence/2026-12-product-governance-mechanisms/contract-snapshot-amendment4.md specs/2026-12-product-governance-mechanisms.md` shows exactly one hunk at line 91 (C-42), adding `test_phase21_product_umbrella` to the superseded-assertion brace list and changing no other token. `git show --stat f8636c9` confirms the amendment commit touches only the spec line, the snapshot, the two round-11 dispatch files, and one dossier row. The named fixture was inspected in `tests/test_phase21_product_umbrella.py`, the contract was checked with `validate_spec.sh`, and the caps were measured directly.

## Verification

| Check | Result | Witness |
|---|---|---|
| Amendment diff is confined to C-42 | pass | Single hunk: the only difference is `test_phase2_orient_and_graph` gaining `,test_phase21_product_umbrella` inside the brace list. All other contract text is byte-identical to the snapshot. |
| Dossier row documents only this change | pass | `git show f8636c9 -- dossier.md` adds one line (Amendment 4) and removes nothing; it names the fixture, the missing key, the changed fast-path return, the unaffected severity assertion, and the intended completion. |
| Added path matches the superseded fixture | pass | `tests/test_phase21_product_umbrella.py::test_ac3_severity_optin_and_invalid_schema` (line 687) is the only hand-written `schema_version: 4` schema in the file (line 693, grep for `schema_version: 4` returns one hit). Its frontmatter has profile, enforcement, schema_version, index_layout, unknown_key_policy, and foundational_anchor_severity, and no `coverage_exclude`. |
| The fixture asserts the fast path that the F-1 fill supersedes | pass | Line 701-703 asserts `updated is False` under the comment "sync_schema_file preserves the opt-in on the up-to-date fast path". In `sync_schema_file` (`src/brain79/core/init_project.py:298-306`) a v4 schema with no `handoff_layout` returns False; a canonical-key fill that adds the missing `coverage_exclude` (currently only a `setdefault` at line 329 on the non-fast path) makes this return True, so the assertion is superseded exactly as the dossier states. |
| Fixture completion preserves intent | pass | Adding `coverage_exclude: []` leaves every canonical v4 key present, restoring the fast-path False assertion, while the `foundational_anchor_severity: warning` read at line 698 and the preserved-text assertion at line 704 stay untouched. The later v2 upgrade block (line 707+) is unaffected. |
| Admitted edit is confined to that fixture completion | pass | The dossier limits the edit to adding `coverage_exclude: []` to the hand-written schema. The file has one such schema, so no second fixture is superseded by the same fill, and no assertion needs rewriting. |
| The F-1 fix itself | not verifiable here | The fix-s2-c1 branch is not present in this worktree (`git log --all -S canonical -- src/brain79/core/init_project.py` returns nothing), so the fill behavior is assessed from the dossier claim and the live fixture shape rather than from the fix code. |
| 24000-char cap | pass | Validator char count 23937 (limit 24000). |
| 1000-char line cap | pass | Longest line 948 (C-42, line 91); the amendment lengthens it by 37 characters. |
| 160-line cap | pass | 152 lines. |
| Validator | pass (expected hash only) | `validate_spec.sh` exits 1 solely on `frozen_sha256` mismatch (declared `deca3b8c...` vs canonical `f93b3006...`), which is expected until re-freeze; the only other output is the uncounted density advisory (23937 chars, 152 lines). |

## Findings

| # | Severity | Location | Finding | Witness |
|---|---|---|---|---|
| - | - | - | None | - |

No blocker or major defects were found in the Amendment 4 C-42 change or the dossier Amendment 4 row.

PASS
