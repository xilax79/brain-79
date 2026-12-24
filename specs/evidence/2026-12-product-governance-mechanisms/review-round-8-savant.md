# Adversarial review round 8 (confirmatory scoped Amendment 2) — SPEC-202612-product-governance-mechanisms

Reviewer: pi/opencode-go/subq-savant-1.4-free@high. Restricted scope: only the Amendment 2 patch lines, i.e. `specs/2026-12-product-governance-mechanisms.md` diffed against `specs/evidence/2026-12-product-governance-mechanisms/contract-snapshot-amendment2.md` (C-42 smoke segment removed, granular C-43 smoke clause added, C-44..C-47 renumbered, AC-11 `Verifies` extended), plus the aligned Amendment 2 row in the dossier Amendments section.

Precondition: `git merge --ff-only feat/wiki-quality-e3-governance` fast-forwarded the worktree to `363bcc1`. An untracked round-7 report byte-identical to the branch copy blocked the merge and was removed first; no content was lost. The `frozen_sha256` mismatch is expected until re-freeze and is outside this scope by instruction.

## Verification notes

1. **Patch scope.** The contract diff against the snapshot has exactly four hunks: the adversarial `rounds` counter (6 to 7), the C-42 line, the C-42..C-47 block (old C-42..C-46), and AC-11 `Verifies` (`, C-47` added). No other contract line changed.
2. **Round-7 closures present in C-43.** Each repair is spelled out: (1) `s21_ac6` past-timestamp touch of the features fixture; (2) `e2s3_ac10` re-anchored with the C-44 protected list, marked `anticipatory of C-29 at S3, not a G3 failure`; (3) `e2s3_ac11` re-anchored with the C-42 allowlist and C-44 protected diff, `lint_organizational inclusion kept`. C-43 also requires `check tags and descriptions preserved verbatim` and `every other pre-existing line byte-identical to base`.
3. **Protected-diff supersessions consistent.** Both item (2) (`C-44 protected list`) and item (3) (`C-44 protected diff`) now reference C-44, matching the dossier row (`the C-44 list` in both places). The live `smoke.sh:2350` and `:2365` protected diffs still name `.brain-79/SCHEMA.md`, which the C-29 candidate must change; the C-44 reference drops it, as intended.
4. **Renumbering behavior-neutral.** New C-44..C-46 are byte-identical to old C-43..C-45 and new C-47 to old C-46 except old C-46's internal `excluded by name under C-43` now reads `under C-44`. AC-11 verifies all six. No stale C-4x reference remains elsewhere in the spec.
5. **Dossier row.** It matches C-43 on the three repairs, the C-44 lists, the C-42 allowlist, the verbatim tags/descriptions, and the byte-identical guard; it uses short base `8c700af`.

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-1 | blocker | introduced-by Amendment 2 | C-42 (line 91) vs C-43 (line 92); dossier Amendment 2 row | The snapshot's C-42 admitted `NEW smoke.sh blocks`, but the patched C-42 confinement whitelist no longer contains `smoke.sh`, while C-43 now requires `smoke.sh` changes. Witness: a candidate implementing exactly the three C-43 repairs yields `smoke.sh` in `git diff --name-only 8c700afcce240ba613eb79d02b99f7c5b15b1255`, so C-43 admits the edit and C-42 rejects it; no candidate satisfies both. The dossier row compounds it by saying `C-42/C-43 are amended to admit three enumerated smoke.sh repairs`, which is false of C-42 as written. Deciding test: none in the tree; AC-11 names `tests/test_product_governance_mechanisms.py::test_candidate_diff_confinement`. | Keep `smoke.sh` in C-42's path list (e.g. `smoke.sh edits bounded by C-43`), or state explicitly that C-43 governs `smoke.sh` independently of C-42, and align the dossier row. |
| SP-2 | major | introduced-by Amendment 2 | C-43 (line 92) | Items (2) and (3) cite base `8c700afcce240ba613eb79d02b99f7c5b1255` (37 chars), while the same line's byte-identical guard and C-42 use `8c700afcce240ba613eb79d02b99f7c5b15b1255` (40 chars). Witness: `git cat-file -t 8c700afcce240ba613eb79d02b99f7c5b1255` -> `fatal: Not a valid object name` != `git cat-file -t 8c700afcce240ba613eb79d02b99f7c5b15b1255` -> `commit`; deciding test: none (a repaired `e2s3_ac10/ac11` would fail its runtime `rev-parse`). Separately, the patch raises the contract from 23526 to 24091 chars: `contract exceeds 24000 chars (found 24091)` from the spec79 validator, while the snapshot validates at 23526. | Use the C-42 base hash in both re-anchor repairs and trim C-43 (or another contract line) below the 24000-char cap; re-run the spec79 validator. |

Counted findings: 1 blocker + 1 major = 6 credits.

CHANGES
