# Adversarial review round 9 (second confirmatory scoped Amendment 2) — SPEC-202612-product-governance-mechanisms

Reviewer: pi/opencode-go/subq-savant-1.4-free@high. Restricted scope: only the round-8 patch lines (`9fd4d43` against `363bcc1`) in `specs/2026-12-product-governance-mechanisms.md` (C-42/C-43, plus the length-only C-24 trim) and the dossier Amendment 2 row and round-8 ledger note.

Precondition: `git merge --ff-only feat/wiki-quality-e3-governance` fast-forwarded the worktree to `9fd4d43`. An untracked `review-round-8-savant.md` blocked the merge; it was removed only after a byte comparison showed it identical to the incoming tracked copy, so no content was lost. The `frozen_sha256` mismatch and the non-PASS last ledger verdict are the expected mid-amendment state and are outside this scope by instruction.

## Closure verification

1. **`smoke.sh` no longer contradicts C-42/C-43.** C-42 (line 91) lists `smoke.sh` (bounded by C-43), and C-43 (line 92) governs exactly those `smoke.sh` changes (additive NEW-tagged blocks plus the three enumerated repairs). Every path admitted by C-43 is now admitted by C-42.
2. **Base citations resolve.** `git rev-parse 8c700af^{commit}` prints `8c700afcce240ba613eb79d02b99f7c5b15b1255`, the same commit named in full by the C-43 byte-identical guard and by C-42. Items (2) and (3) use the resolvable short form.
3. **Contract fits the caps.** The contract is 23916 bytes (`wc -c`) and 152 lines, under the 24000-char cap. The spec79 validator reports only `ADVISORY: contract density above 85 percent (chars=23913, lines=152)`, `adversarial.status: last ledger verdict is not PASS`, and the `frozen_sha256` mismatch; no character or line cap violation.
4. **Dossier `per C-44` fix.** Dossier line 42 now reads `per C-44`, and C-44 is the empty-diff clause that covers the frozen legacy `specs/2026-12-opencode-mcp-harness.md`.

The C-24 parenthetical trim and the item-(2) rationale trim are non-normative: C-23 still states absent-key exclusion behavior and C-26 still requires the absent-key parity test.

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-1 | minor | introduced-by Amendment 2 round-8 patch | `specs/evidence/2026-12-product-governance-mechanisms/dossier.md:115` | The new round-8 ledger row directly follows the round-7 deviation bullet with no blank line; gfm renders it inside that bullet as prose instead of a table row (`printf '%s\n' '- bullet' '| 1 | a | b |' \| pandoc -f gfm -t html` yields `<li><p>bullet \| 1 \| a \| b \|</p></li>`). The recorded data itself is intact. | Insert a blank line before the row so the ledger table parses. |

Counted findings: 0 blockers + 0 majors = 0 credits; 1 uncounted minor.

PASS
