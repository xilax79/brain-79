# Adversarial review round 4 (confirmatory pass 2, priced protocol) — SPEC-202612-product-governance-mechanisms

Reviewer: pi/opencode-go/subq-savant-1.4-free@high. Restricted scope: only the lines changed by the pass-2 patches versus `specs/evidence/2026-12-product-governance-mechanisms/contract-snapshot-pass2.md` (C-5 `var` clause, C-6 non-removed-only clause, C-10 added cases, C-37 hyphen-segment proper-noun exception, `adversarial.rounds`).

## Verification of the three required checks

1. **Hyphen-segment exception and the C-38 recount.** Re-implemented the C-37 predicate at base `8c700afcce240ba613eb79d02b99f7c5b15b1255` over the C-38 bullet regex, fence masking, and exclusions. The new segment rule leaves `non-Python` unchanged (`Python` is a segment), so the base recount is 98 changeable lines in 23 articles, matching C-38/C-39. Removing only the segment clause reproduces the pass-2 witness count of 99 lines in 24 articles, with `decisions/adr-022-polyglot-ast-guards-and-context-stats.md:32` as the sole differing line. `features/cross-platform-and-lock-isolation.md:35` (`FIFO-evicting dict capped ...`) still lowercases whole-core to `fifo-evicting` because neither segment is in the set, the core is not all-caps, and the next two tokens are lowercase.
2. **C-6 vacuous acceptance.** The non-block branch now reads "if the change is not removed-only and every required text satisfies C-5", so a removed-only verified-only change with an empty required set can no longer pass vacuously; the following clause keeps the today behavior for removed-only on the verified-only path. C-10 pins this with "a verified-only removed-only strict block", alongside the both-path removed-only acceptance that must still pass under strict.
3. **Class-qualified `var` presence.** C-5 now requires substring `<Class>.var <name>` only. Required `Cache.var timeout` against a body documenting only `Other.var timeout` has no match and is rejected; C-10 pins exactly this negative cross-class witness.
4. **Rounds count.** `adversarial.rounds: 3` mirrors the three numeric ledger rows currently in the dossier (pass 1, reset pass 1, pass 2); the spec79 validator reports no ledger-row mismatch. The confirmatory round is the next row and is the author's to record.

## Findings

| ID | Severity | Location | Evidence | Required change |
|---|---|---|---|---|
| — | — | — | No defect introduced by the reviewed patch lines. | — |

PASS
