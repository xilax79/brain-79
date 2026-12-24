# Adversarial review round 7 (scoped amendment round) — SPEC-202612-product-governance-mechanisms Amendment 2

Reviewer: pi/opencode-go/subq-savant-1.4-free@high. Restricted scope: the C-42 line diffed against `specs/evidence/2026-12-product-governance-mechanisms/contract-snapshot-amendment2.md`, plus the Amendment 2 row in the dossier Amendments section. The frozen_sha256 mismatch is expected until re-freeze and is outside this scope by instruction. The `git merge --ff-only feat/wiki-quality-e3-governance` precondition reported "Already up to date".

## Verification of the required checks

1. **Only the C-42 line changed in the contract.** `diff -u contract-snapshot-amendment2.md specs/2026-12-product-governance-mechanisms.md` yields exactly one hunk, C-42. Every other contract line, C-1 through C-41 and C-43 through C-46, is byte-identical to the snapshot. The dossier diff adds exactly one row, under `## Amendments` (line 114).
2. **The tag/length trimming changes no scope.** A word-level diff of the C-42 line shows only three removals of the provenance annotation `(Amendment 1)`, the abbreviation `through brain79_session_commit/brain79 migrate --apply` to `via session_commit/migrate --apply` (both command names are still fully spelled in C-41), and the inserted `+ Amendment 2 repairs (s21_ac6 touch; e2s3_ac10/11 re-anchor)`. No path, qualifier, or noun scope is added or removed by the trimming. The line grows by one character (991 to 992).
3. **s21_ac6 repair is required and minimal.** The base REF smoke log fails the same check (`smoke-ref-s1.log:17`), so it is pre-existing, not an S1 regression. I reproduced the crossover manually: the file mtime is rendered in UTC (`drift.py:1306`, `datetime.fromtimestamp(mtime, tz=UTC)`) while the fixture writes `date +%F` in local time, so at 23:5x local (-03) the feature date is 2026-12-22 against a product `last_updated` of 2026-12-21, `has_ts_drift_m` is true, and `migrate --apply` skips anchoring (`migration.py:563-575`). Touching the features fixture to a past timestamp made the same fixture anchor (count 0 to 1). No other line of the block needs to change.
4. **e2s3_ac11 repair is required and sufficient at S1.** The HEAD log fails only this E2 check among the pair (`smoke-head-s1.log:85`), while REF passes it (`smoke-ref-s1.log:85`). Re-anchoring to 8c700af plus the C-42 allowlist makes it pass: the 8c700af..HEAD path set is fully inside C-42 (the `.brain-79/` catch-all covers the index/lock/changelog paths; the anchor mirror, gauntlet script and spec/evidence are named), and `src/brain79/core/lint_organizational.py` is in that diff, so the inclusion condition still holds. Descriptions are untouched.
5. **e2s3_ac10 repair is not required by the S1 G3 evidence.** Both HEAD and REF pass it (`smoke-head-s1.log:84`, `smoke-ref-s1.log:84`); the HEAD run is `pass=89 fail=2` with only s21_ac6 and e2s3_ac11 failing (`smoke-head-s1.log:92`). Its protected list would only trip at S3, after C-29 changes `.brain-79/SCHEMA.md`.
6. **No other behavior change.** The commit touches the spec, one dossier row, two snapshots, and two dispatch files; `smoke.sh` itself is unchanged, so nothing executes differently until the repair fix cycle.

## Findings

| ID | Severity | Location | Evidence | Required change |
|---|---|---|---|---|
| F-1 | major | C-42 line, `e2s3_ac10/11 re-anchor`; dossier Amendment 2 row (2) | `smoke-head-s1.log:84` PASS e2s3_ac10 and `:92` `pass=89 fail=2` (only s21_ac6 and e2s3_ac11 failed); `smoke-ref-s1.log:84` PASS. The row presents ac10 as a G3-smoke supersession although it passed. | Drop the e2s3_ac10 repair, or record it explicitly as anticipatory of C-29 at S3 (not a G3 failure) and state the exact new base and protected list in C-42. |
| F-2 | major | C-42 line; dossier row (3); `smoke.sh:2365` | ac11's trailing protected-diff condition still lists `.brain-79/SCHEMA.md`, which C-29 mandates changing at S3, while the ac10 repair is being made precisely to drop that path. The dossier only re-anchors ac11's base and allowlist. | State whether that trailing list becomes C-43; otherwise ac11 will fail at the S3 G3 and the two repairs apply opposite policies to the same superseded assertion. |

Note (not a finding): re-anchoring while keeping the descriptions verbatim leaves "vs E2 base" text in both check descriptions. That is required by the amendment, so it is recorded here only so the S3 gate log is not misread.

CHANGES
