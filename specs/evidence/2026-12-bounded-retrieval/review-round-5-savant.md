# Adversarial review round 5 (fresh-cycle pass 1) — SPEC-202612-bounded-retrieval

- Reviewer: pi/opencode-go/subq-savant-1.4-free@high (blind to the author transcript)
- Protocol: schema 2, fresh-cycle pass 1, budget 10 credits (blocker 4, major 2, minor 0)
- Inputs: the current spec at `5a219fe`, the dossier, and every `context_refs` path; the validator exits 0 (advisory: draft rounds >= 7, escalation decision recorded in the dossier).
- Spent: 0 blockers + 1 major (2 credits) = 2/10; 5 minors at 0. Ids continue after round 4 (SP-24..SP-27).

## Prior findings

The prior cycle's SP-24..SP-27 are closed by the current C-11/C-13: the total is now the exact whole-output length, the anchor baseline is qualified in C-11, the overflow line is emitted only for `k>0`, and the prefix/shed algorithm is stated. The evidence-ledger `path:line` rows are unchanged and still match the current tree (re-verified in the earlier rounds against files untouched since `da8420c`).

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-28 | major | introduced-by SP-25 | C-11, C-13 | The anchor pointer baseline is included "when the anchor is unsurfaced", but the anchor's surfaced status is itself decided by the manifest prefix/shed outcome that the baseline feeds. The two assumptions are both self-consistent, so the outcome is not unique. Witness: anchor is the last manifest candidate, whole-output length before it 63920, anchor entry 60, pointer baseline 100, overflow line 45 -> reading1 (assume surfaced, no baseline) emits the anchor: 63980 <= 64000, final 63980 != reading2 (assume unsurfaced, baseline) omits it: 63920 + 100 = 64020 > 64000, then sheds and appends the line; deciding test: none (the C-24 fixture boundary is not pinned). | Evaluate the anchor entry first with no pointer baseline (emitting makes it surfaced); add the baseline only after the anchor is definitively omitted, and state the evaluation order so the fixed point is unique. |
| SP-29 | minor | pre-existing | C-12 | C-12 says every later ranked article is processed as a manifest candidate, but live `orient` skips ranked `INDEX.md` and `SCHEMA.md` before the manifest logic. | State whether index articles are skipped or manifested. |
| SP-30 | minor | pre-existing | C-8 | "the primary candidate set at any rank" is not defined; it can mean every scored primary or only the top-`N` returned list, which changes whether a rank `N+3` ADR may re-enter as a discounted expansion. | Define the set as every scored primary before truncation. |
| SP-31 | minor | pre-existing | C-13 | The fit total is "the exact whole-output length including manifest framing, prefix entries, the overflow line ..., and the anchor pointer baseline", but the unread tail is not listed even though it is part of the whole output and its length depends on `k`. | Add the unread tail to the enumerated components. |
| SP-32 | minor | pre-existing | C-5 | Removing the inactive-last tuple key also reorders FTS5 results, while C-5 says the FTS5 branch stays unchanged; no test exercises FTS5 inactive ordering (C-18 pins TF-IDF). | Say whether the FTS5 branch keeps the inactive-last key or loses it. |
| SP-33 | minor | pre-existing | C-13, C-17 | C-13 is exactly 1000 characters (the validator's per-line cap) and C-17 is 979, so no further clarification fits on either line without a restructure. | Split C-13 and C-17 into shorter items or a table before the next patch round. |

CHANGES
