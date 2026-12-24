# Adversarial review round 4 (confirmatory pass 2) — SPEC-202612-bounded-retrieval

- Reviewer: pi/opencode-go/subq-savant-1.4-free@high (blind to the author transcript)
- Protocol: schema 2, confirmatory pass 2, budget 6 credits (blocker 4, major 2, minor 0)
- Scope: only the lines changed by the pass-2 patches (C-11, C-13, C-25) against `specs/evidence/2026-12-bounded-retrieval/contract-snapshot-pass2-start.md`. The current spec validates (exit 0).
- Spent: 0 blockers + 2 majors (4 credits) = 4/6; 4 minors recorded at 0. Ids continue after round 3 (SP-19..SP-23).

## Closure of round-3 findings

| Round-3 id | Verdict now | Evidence |
|---|---|---|
| SP-19 C-11 missing base length | closed | C-11 now starts from "the exact newline-joined length of sections already emitted". |
| SP-20 C-11/C-13 overflow-line circularity | closed | C-13 now decides greedily, sheds from the end, increments `k`, and recomputes the line until the total is at most 64000. |
| SP-21 C-11 anchor reserve unqualified | partially closed | C-13 now suppresses the anchor when it is among surfaced ranked articles, but C-11 still names the pointer-line baseline unconditionally (SP-25). |
| SP-22 C-17 line length | open | C-17 is still 979 characters against the 1000-character cap; recorded, no patch. |
| SP-23 C-16 two-branch atomicity | open | Recorded as accepted debt in the dossier. |

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-24 | major | introduced-by SP-20 | C-13 | C-13 bounds the shed loop by "the total including the line" but never defines that total, and it no longer bounds the anchor pointer by C-10 (the previous text had "subject to C-10 (omitted when it does not fit)"). If the total excludes the anchor pointer, the pointer is emitted after the loop and overflows. If it includes the pointer, the rule is unsatisfiable at the boundary because nothing sheds the pointer. Witness: anchor not ranked, no manifest entry, 63950 before the anchor, pointer 100 -> reading1 (total excludes the pointer) emits it, final 64050 > 64000 != reading2 (total includes the pointer) is stuck at 64050 with no shed rule; deciding test: none (the C-24 fixture boundary is not pinned). | Define the total as the exact whole-output length including the anchor pointer baseline, and add a rule that omits the pointer when even the shed manifest plus pointer exceeds 64000. |
| SP-25 | minor | introduced-by SP-21 | C-11 | C-11 decides manifest candidates "against the anchor pointer-line baseline" without the qualifier C-13 now states ("only when the anchor is not among surfaced ranked articles"), so a ranked anchor is still reserved as a pointer. The over-reserve is conservative but changes which entries shed at the boundary. | Qualify the baseline with "when the anchor is not among surfaced ranked articles". |
| SP-26 | minor | introduced-by SP-20 | C-13 | "THE final line SHALL be `+<k> more ...`" is unconditional, while the preceding clause only counts the line "whenever at least one candidate would be omitted"; at `k=0` it reads as requiring `+0 more ...`. | Say the line is emitted only when `k > 0`. |
| SP-27 | minor | introduced-by SP-20 | C-13 | "entries SHALL be shed from the end" is undefined when no entry has been emitted and the first candidate already does not fit; the loop has nothing to shed while the total may still exceed 64000. | State that a non-fitting first candidate is omitted directly and that omission repeats until the total fits or no candidate remains. |

CHANGES
