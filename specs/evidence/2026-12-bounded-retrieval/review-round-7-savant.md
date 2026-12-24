# Adversarial review round 7 (fresh-cycle confirmatory pass 2) — SPEC-202612-bounded-retrieval

- Reviewer: pi/opencode-go/subq-savant-1.4-free@high (blind to the author transcript)
- Protocol: schema 2, confirmatory pass 2, budget 6 credits (blocker 4, major 2, minor 0)
- Scope: only C-11 and C-13 as changed by the fresh pass-2 patches against `specs/evidence/2026-12-bounded-retrieval/contract-snapshot-fresh-pass2-start.md`. The current spec validates (exit 0; rounds advisory already covered by the dossier escalation decision).
- Spent: 0 blockers + 0 majors = 0/6; 2 minors at 0. Ids continue after round 6 (SP-34..SP-37).

## Prior findings

| Round-6 id | Verdict now | Evidence |
|---|---|---|
| SP-34 ranked-but-omitted anchor disappears | closed | C-13 now suppresses the anchor "only when surfaced (inlined/emitted)"; a ranked-omitted anchor is unsurfaced, so the pointer is emitted subject to the total. The ranked candidate is decided baseline-free and the baseline counts only afterwards, so the fixed point is unique. |
| SP-35 anchor missing from the surfaced set | closed | C-13 now says "anchor section surfaced, pointer not". |
| SP-36 long lines | open (minor) | C-13 is 994 characters, C-17 979, C-26 951 against the 1000-character cap (SP-38). |
| SP-37 pointer baseline double-count | closed | C-13 now states the pointer is "counted in the total" and stands iff that total is at most 64000. |

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| SP-38 | minor | pre-existing | C-13, C-17, C-26 | C-13 is 994 characters, C-17 979, C-26 951 against the validator's 1000-character per-line cap; no further clarification fits on those lines. | Restructure the long items (shorter clauses or a table) before the next patch round. |
| SP-39 | minor | introduced-by SP-34 | C-13 | When `k>0` but no entry was emitted, C-13 requires the overflow line and forbids the framing, but does not say where the line sits relative to a following anchor pointer. Live code appends it inside the manifest block, which no longer exists in that case. | State the position of the overflow line when the framing is absent. |

PASS
