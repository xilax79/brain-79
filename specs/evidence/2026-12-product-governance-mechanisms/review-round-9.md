# Adversarial review round 9 (second confirmatory scoped Amendment 2, priced protocol) — SPEC-202612-product-governance-mechanisms

Reviewer: pi/opencode-go/deepseek-v4.1-flash@high. Restricted scope: only the round-8 patch lines — `specs/2026-12-product-governance-mechanisms.md` diffed against `specs/evidence/2026-12-product-governance-mechanisms/contract-snapshot-amendment2.md` limited to C-42/C-43/AC-11 plus the dossier Amendment 2 row and round-8 ledger note, including the dossier `per C-44` fix. Base merge precondition satisfied via `git merge --ff-only feat/wiki-quality-e3-governance` (post-merge HEAD `9fd4d43`; the untracked round-8 report was byte-identical to the incoming tracked copy and was removed before the fast-forward). The `frozen_sha256` mismatch remains expected until re-freeze and is out of scope.

## Round-8 closure verification

1. **C-42/C-43 smoke contradiction closed.** C-42's exhaustive path list now includes `smoke.sh` (bounded by C-43), so every `smoke.sh` edit admitted by C-43 is within C-42's confinement.
2. **Resolvable short base.** C-43 items (2) and (3) cite `8c700af`; `git rev-parse 8c700af^{commit}` exits 0 and returns `8c700afcce240ba613eb79d02b99f7c5b15b1255`, which matches the full SHA in the C-43 preamble byte-identical guard and in C-42.
3. **Contract caps fit.** The spec79 validator on the current spec reports only the expected mid-amendment `adversarial.status` last-verdict and `frozen_sha256` hash mismatches plus the density advisory; it reports no 24000-char or line cap violation (`chars=23913`, `lines=152`). The C-24 absent-key parenthetical trim leaves C-23's absent-key rule and C-24's fixed exclusion list intact.
4. **Dossier cross-reference fixed.** Dossier line 42 now says the frozen legacy spec stays byte-identical `per C-44`, matching C-44's empty-diff list.
5. **Renumbering and AC-11.** C-44..C-47 and AC-11 `Verifies: C-42, C-43, C-44, C-45, C-46, C-47` remain internally consistent; the round-8 ledger row is the eighth counted row mirroring `adversarial.rounds: 8`.

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| — | — | — | — | No defect in the scoped round-8 patch lines; all four closures verified. | — |

PASS
