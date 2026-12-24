# Adversarial review round 10 (scoped Amendment 3, priced protocol) — SPEC-202612-product-governance-mechanisms

Reviewer: pi/opencode-go/deepseek-v4.1-flash@high. Restricted scope: only the Amendment 3 patch lines — `specs/2026-12-product-governance-mechanisms.md` diffed against `specs/evidence/2026-12-product-governance-mechanisms/contract-snapshot-amendment3.md` (C-2 var scope, C-10 plain-assignment case, scope-neutral trims in Invariants and C-43 preamble) plus the dossier Amendment 3 row. Base merge precondition satisfied via `git merge --ff-only feat/wiki-quality-e3-governance` (already up to date at `e1990e5`). The `frozen_sha256` mismatch remains expected until re-freeze and is out of scope.

## Amendment 3 closure verification

1. **Decidable `var` scope.** C-2 now restricts `var` to class-level annotated and plain assignments and explicitly excludes instance attributes and base-list-only changes from producing a required text. This matches the extractor boundaries (`if isinstance(item, ast.AnnAssign)` in `extract_public_python_signatures`; plain assignments join in fix-s1-c4 per the dossier row) and removes the previous open reading of "`var` difference".
2. **Added-class clause matches extractor detection.** `_python_required_and_removed_renderings` emits `class <Class>` only when the class is absent from `base_sigs` and its extracted method/`var` dict is empty; C-2 now says "an added class with no method or `var` entries SHALL render `class <Class>`", matching that condition. Added classes with entries continue under the method and `var` rendering clauses.
3. **C-10 plain-assignment and cross-class cases.** C-10 requires C-5 class/`var` presence including plain-assignment and cross-class `var` cases (`Cache.var timeout` required, only `Other.var timeout` documented rejects), so the negative cross-class assertion is retained and the plain-assignment case is pinned.
4. **Trims change no scope.** The Invariants trim keeps all other spec files byte-identical and keeps this spec `in_progress` until the E6 UAT; C-44 still names the frozen legacy spec and the dossier records its validator debt by name. The C-43 preamble short base `8c700af` resolves uniquely to `8c700afcce240ba613eb79d02b99f7c5b15b1255` (confirmed with `git rev-parse 8c700af^{commit}`). C-24 was already trimmed in Amendment 2 round 8.
5. **Contract caps fit.** The contract is 23906 characters across 152 lines, with a maximum line length of 918 characters, within the 24000-char and 1000-char-line caps. The spec79 validator reports only the expected `frozen_sha256` mismatch (declared `87c513252d1e50cd62e2204341ef61900c843b06408296f9b20f08e1d19a856a` vs canonical `3b5f441b22c3728109d68bb1cda61fa1fcfd7010cd192962c41e5569aa6bfdab`) plus the density advisory.
6. **Dossier Amendment 3 row accurate.** It records the plain-assignment extractor change in fix-s1-c4, the C-2 scope pin, the C-10 addition, and the scope-neutral trims matching the patch.

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| — | — | — | — | No defect in the scoped Amendment 3 patch lines; all six verifications hold. | — |

PASS
