# Adversarial review round 9 (scoped cycle, pass 2) — SPEC-202612-bounded-retrieval

- Reviewer: pi/opencode-go/subq-savant-1.4-free@high (blind to the author transcript)
- Protocol: schema 2, scoped-cycle pass 2 (freeze gate), budget 6 credits (blocker 4, major 2, minor 0)
- Scope: only the C-11 anchor-baseline alignment patch against `contract-snapshot-fresh-pass2-start.md`, and its interaction with C-13. Scoped pass 1 (round 8) returned PASS. The current spec validates (exit 0; rounds advisory already covered by the dossier escalation decision).
- Spent: 0 blockers + 0 majors = 0/6; no minors.

## Assessment

C-11 reads "manifest candidates per C-12/C-13 decided per C-13 anchor rule (anchor candidate baseline-free; pointer baseline counted only once the anchor is unsurfaced)". C-13 reads "its ranked candidate decided baseline-free, baseline counting later once unsurfaced (unranked/ranked-omitted)". The two now agree on all three states:

- Ranked and surfaced (inlined or an emitted manifest entry): no pointer baseline.
- Ranked and omitted, or unranked: the pointer baseline is counted, once, inside the same complete total C-13 defines.
- The unread tail stays on the exact surfaced set, with the anchor section surfaced and the pointer not.

No decidable value, path, cap, constant, or ordering changed in this patch; C-11 is 735 characters and C-13 is 994, both under the validator's 1000-character cap.

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| - | - | - | - | No findings in the scoped patch. | - |

PASS
