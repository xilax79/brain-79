# Adversarial review round 8 (scoped cycle, pass 1) — SPEC-202612-bounded-retrieval

- Reviewer: pi/opencode-go/subq-savant-1.4-free@high (blind to the author transcript)
- Protocol: schema 2, scoped-cycle pass 1, budget 10 credits (blocker 4, major 2, minor 0)
- Scope: only the C-11 anchor-baseline alignment patch (`a50f30f`, diff against `6d5e7b6d351459eafa232dda4e90dbefdbca3881`) and its interaction with C-13. The current spec validates (exit 0; rounds advisory already covered by the dossier escalation decision).
- Spent: 0 blockers + 0 majors = 0/10; no minors. Ids would continue after round 7 (SP-38..SP-39).

## Assessment of the scoped patch

C-11 changed from "decided against the anchor pointer-line baseline (per C-13 anchor rule)" to "decided per C-13 anchor rule (anchor candidate baseline-free; pointer baseline counted only once the anchor is unsurfaced)". This matches C-13's "its ranked candidate decided baseline-free, baseline counting later once unsurfaced (unranked/ranked-omitted)" and does not change any other decidable value:

- The anchor's own manifest candidate is tested with no pointer baseline; the baseline enters only after the anchor is unsurfaced (unranked, or ranked and omitted). No fixed point remains.
- The pointer baseline is counted once, in the same total C-13 defines (emitted sections, framing, prefix entries, overflow line for `k>0`, exact-set tail).
- The unread tail stays on the exact surfaced set, and C-13 still fixes the anchor section as surfaced and the pointer as not.
- No new constant, path, cap, or ordering is introduced; C-11 grows from 684 to 735 characters and C-13 stays at 994, both under the 1000-character validator cap.

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| - | - | - | - | No findings in the scoped patch. | - |

PASS
