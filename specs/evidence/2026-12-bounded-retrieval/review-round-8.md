# Adversarial review round 8 (scoped cycle pass 1) — SPEC-202612-bounded-retrieval

Scope: the C-11 anchor-baseline alignment patch (`git diff 6d5e7b6d351459eafa232dda4e90dbefdbca3881 -- specs/2026-12-bounded-retrieval.md`) and its interaction with C-13. The patch aligns C-11 with the C-13 anchor rule: the ranked anchor candidate is decided baseline-free, and the pointer baseline is counted only once the anchor is unsurfaced (unranked, or ranked and omitted); C-11 and C-13 now agree that the pointer baseline is not counted while the ranked anchor candidate is being evaluated and is counted during later prefix shedding only after that candidate is omitted/unsurfaced. No introduced-by defect was found in the aligned wording or its interaction with C-13.

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| - | - | - | - | No findings within the C-11 anchor-baseline alignment patch scope. | - |

PASS
