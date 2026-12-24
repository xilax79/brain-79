# Adversarial review round 6 (fresh-cycle pass 2) — SPEC-202612-bounded-retrieval

- Reviewer: pi/opencode-go/subq-savant-1.4-free@high (blind to the author transcript)
- Protocol: schema 2, fresh-cycle pass 2, budget 6 credits (blocker 4, major 2, minor 0)
- Scope: only lines changed since `specs/evidence/2026-12-bounded-retrieval/contract-snapshot-fresh-pass1.md` (C-8, C-11, C-13, C-23). The current spec validates (exit 0; rounds advisory already covered by the dossier escalation decision).
- Spent: 0 blockers + 1 major (2 credits) = 2/6; 3 minors at 0. Ids continue after round 5 (SP-28..SP-33).

## Prior findings

| Round-5 id | Verdict now | Evidence |
|---|---|---|
| SP-28 anchor baseline circularity | closed, with a new side effect | C-11/C-13 now condition the baseline on ranked membership, which is fixed before the decisions. The ranked-but-omitted anchor case is SP-34. |
| SP-29 C-12 index-article skip | open | Not patched. |
| SP-30 C-8 primary-set definition | closed | C-8 now says "primaries with score above `0`". |
| SP-31 C-13 fit total omits the tail | closed | C-13 now lists "tail from the exact surfaced set". |
| SP-32 C-5 FTS5 inactive ordering | open | Not patched. |
| SP-33 C-13/C-17 line headroom | worse | C-13 is now 992 characters, C-17 979, C-26 951 against the 1000-character cap (SP-36). |

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-34 | major | introduced-by SP-28 | C-3, C-13 | C-13 now says the anchor section or pointer appears "only when the anchor article is not among the ranked articles". When the anchor is ranked but shed from the manifest, it is neither inlined nor manifested, and no pointer is emitted, so the foundational anchor disappears from the output. Live `orient` emits the pointer whenever the anchor is not in `surfaced_rels`, and C-3/Invariants say the anchor section or pointer sits outside the count and inside C-10. Witness: anchor ranked and omitted by shedding -> reading1 (C-3: anchor outside the count) emits the pointer; reading2 (C-13: only when not ranked) emits nothing; deciding test: none (C-24 does not assert anchor presence). | Keep the baseline tied to ranked membership but suppress the pointer only when the anchor was actually surfaced; if a ranked anchor is omitted, emit the pointer subject to C-10. |
| SP-35 | minor | introduced-by SP-28 | C-11, C-13 | The "exact surfaced set" is defined as "(inlined plus emitted entries, omitted unsurfaced)" and never says whether an emitted anchor section or pointer counts as surfaced for the unread tail. Live code excludes the anchor from the tail only when the section inlines, not when the pointer stands. | Name the anchor in the surfaced-set definition for both the section and pointer cases. |
| SP-36 | minor | pre-existing | C-13, C-17, C-26 | C-13 is 992 characters, C-17 979, and C-26 951 against the validator's 1000-character per-line cap, so any further clarification on those lines is rejected. | Restructure the long items (shorter clauses or a table) before the next patch round. |
| SP-37 | minor | introduced-by SP-28 | C-13 | The fit total already includes the "pointer baseline (anchor not ranked)", and the later clause says the pointer stands iff "the total with it" is at most 64000; if the baseline is already counted, the clause is tautological and its "otherwise omitted" branch is unreachable, while if it is not counted the earlier total is wrong. | State once whether the pointer is inside the fit total, and test the pointer against the total without double-counting it. |

CHANGES
