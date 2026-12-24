# Amendment 2 v2 scoped review (savant, pass 1)

Scope: only the Amendment 2 v2 changes in `specs/2026-12-bounded-retrieval.md` (C-35 rewrite, the `verification_commands` `bash smoke.sh` entry, the AC-8 Test ref), diffed against `a31c7a60dfd09a156939ab4155091c700aca52d7`, plus whether the three named `smoke.sh` checks pass at HEAD and at REF (`f676b18` plus candidate `smoke.sh`) without weakening protected surfaces. No spec or product code was edited.

## Verification

Under the practical reading of C-35 (union of the C-30 explicit surfaces and the check-specific paths; the four C-29-listed `src/` modules excluded or omitted), all three checks pass at both trees:

- HEAD (`f1c5be4`): `NEW S1@e1-spec-contract AC-10` PASS, `NEW S3@e2--scars--roadmap AC-10` PASS, `NEW S3@e2--scars--roadmap AC-11` PASS (changed non-empty, disallowed empty, vs-`8c700af` lint clause present).
- REF (`f676b18` plus candidate `smoke.sh`): all three PASS (only `smoke.sh` differs from the base, so protected diffs are empty and the historical lint clause is present).

The strict reading of "protected diffs SHALL be the union of the C-30 surfaces ... with exclusions only for this spec and its evidence" does not pass at HEAD: C-30 includes unlisted `src/brain79/` modules, and a pathspec of `src/brain79` with only the E4 spec/evidence exclusions reports the four C-29-listed modules. Full `bash smoke.sh` was not executed; only the three named checks were evaluated.

## Findings

Credits: 1 major = 2 of 10. No blockers.

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-1 | major | introduced-by amendment-2-round2 | `specs/2026-12-bounded-retrieval.md:88` (C-35, protected-diff union and exclusions) | C-30's surfaces include "unlisted `src/brain79/` modules", so the union requires a `src/brain79` protected diff. The clause also says "with exclusions only for this spec and its evidence", but making that diff empty at HEAD requires excluding the C-29-listed modules `src/brain79/core/context.py`, `src/brain79/core/orient.py`, `src/brain79/cli/dispatch.py`, and `src/brain79/server.py`, which are exactly the four `src/` paths changed from `f676b18` to HEAD. Two competent implementers therefore diverge: one includes `src/brain79` literally and fails the check, the other omits it or adds four exclusions and passes. Witness: HEAD -> reading1 (pathspec includes `src/brain79` with only the E4 spec/evidence exclusions) `NEW S1@e1-spec-contract AC-10` FAIL (`src/brain79/cli/dispatch.py`, `src/brain79/core/context.py`, `src/brain79/core/orient.py`, `src/brain79/server.py`) != reading2 (`src/` omitted, or the four C-29-listed src paths excluded) `NEW S1@e1-spec-contract AC-10` PASS; deciding test: smoke.sh `NEW S1@e1-spec-contract AC-10`. | State the `src/brain79` handling explicitly: either exclude the four C-29-listed modules from the protected diff (and drop "only" from the exclusion clause), or drop `src/brain79` from the smoke protected set and say so, so both HEAD and REF outcomes are fixed by the text. |

CHANGES
