# Adversarial review round 16 (confirmatory scoped Amendment 6) — SPEC-202612-product-governance-mechanisms

Reviewer: pi/opencode-go/deepseek-v4.1-flash@high. Restricted scope: only the round-15 patch on `feat/wiki-quality-e3-governance` (HEAD `8e8bd68`): the dossier Amendment 6 row recording the `smoke.sh` e2s3_ac11 allowlist regex re-sync to amended C-42 as C-43 repair (3) execution, the round-15 ledger row, and the `rounds` counter. Base precondition satisfied via `git merge --ff-only feat/wiki-quality-e3-governance`.

## Verification

1. **Patched scope.** `git diff e05701b..8e8bd68 -- specs/2026-12-product-governance-mechanisms.md` shows one hunk: `adversarial.rounds: 14` -> `15`. No other contract text changed. The dossier patch adds the recorded repair clause to the Amendment 6 row, the round-15 ledger row, and the matching round-15 note.
2. **Rounds mirror and ledger row.** `adversarial.rounds: 15` matches the 15 numeric ledger rows. The round-15 row records both reviewers, `CHANGES`, 0 blockers, 1 major, 0 minors, credits 2, budget cell 10, disposition `PATCH(C-42)`, matching the round-15 outcome (deepseek PASS, savant 1 major; pass-1 budget cell 10 is the validator-required cell under the recorded scoped-row convention). The validator reports no ledger-shape, credit, or rounds-count violation.
3. **Admitted repair surface matches C-42/C-43.** The dossier Amendment 6 row now records the conforming `smoke.sh` e2s3_ac11 allowlist regex re-sync to the amended C-42 as C-43 repair (3) execution, with `smoke.sh` confined by C-43. Amended C-42 already admits the two phase22 files in the superseded-assertion brace list, confined to inverting the cache-visibility assertions; C-43 repair (3) already pins e2s3_ac11 to base `8c700af` with the C-42 allowlist. The recorded repair matches those terms with no fourth repair, no extra path, and no scope widening. The live e2s3_ac11 regex currently mirrors the six pre-amendment test files; the admitted re-sync to amended C-42 adds exactly `test_phase22_fts5_index` and `test_phase22_perf_budgets` and nothing else, with check tag and description preserved per C-43.
4. **Expected validator state only.** The validator exits 1 on the density advisory, `adversarial.status: passed` with last row `CHANGES` (expected until the confirmatory PASS row), and the stale `frozen_sha256` (expected until re-freeze). Contract size remains 152 lines, 23962 scan chars, under caps.

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| — | — | — | — | No defect in the scoped round-15 patch lines: the counter matches the 15 ledger rows, the row records the round-15 disposition, the Amendment 6 row names the smoke re-sync confined to amended C-42 via C-43 repair (3), and no contract text changed beyond `rounds: 15`. | — |

PASS
