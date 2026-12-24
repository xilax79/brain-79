# Adversarial review round 4 (confirmatory pass 2, priced protocol) — SPEC-202612-product-governance-mechanisms

Reviewer: pi/opencode-go/deepseek-v4.1-flash@high. Restricted scope: diff of `specs/2026-12-product-governance-mechanisms.md` against `specs/evidence/2026-12-product-governance-mechanisms/contract-snapshot-pass2.md`, i.e. the C-5 var clause, C-6 non-removed-only clause, C-10 added cases, C-37 hyphen-segment proper-noun exception, and `adversarial.rounds` (`2` -> `3`).

Confirmatory checks:
- C-37/C-38/C-39 closure: for base `adr-022-polyglot-ast-guards-and-context-stats.md:32`, core `non-Python` splits into `non` and `Python`, and `Python` is in the closed set, so the token is preserved and the pinned 98/23 recount stands. For base `cross-platform-and-lock-isolation.md:35`, `FIFO-evicting` has segments `FIFO` and `evicting`, neither in the set, and its core letters are not all-caps, so the whole core lowercases to `fifo-evicting`. Reapplying the patched C-37 predicate to the base tree at `8c700afcce240ba613eb79d02b99f7c5b15b1255` over the C-38 regex and exclusions yields exactly 98 changeable lines in 23 articles, with only `Tree-sitter` and `non-Python` preserved by the proper-noun branches. Witness: base `adr-022:32` stays `non-Python` while base `cross-platform-and-lock-isolation.md:35` becomes `fifo-evicting`; recount equals C-38's 98/23.
- C-6/C-10 closure: the non-block branch now requires the change to be not removed-only, so a verified-only removed-only change cannot satisfy it vacuously and falls to the otherwise branch that blocks or downgrades as today; the separate removed-only clause remains consistent. C-10 now pins a verified-only removed-only strict block alongside the retained both-path removed-only acceptance. Witness: verified-only removal of a public symbol yields an empty required-text set and the non-removed-only condition is false, so `verified_article_public_signature_changed` blocks/downgrades under strict instead of accepting.
- C-5 var closure: the predicate for `<Class>.var <name>` is now substring `<Class>.var <name>` only. Witness: required `Cache.var timeout` against a body documenting only `Other.var timeout` rejects because the body does not contain `Cache.var timeout`. C-10 pins this negative cross-class case.
- Rounds count: `adversarial.rounds: 3` equals the three numeric rows in the dossier ledger (pass 1, reset pass 1, pass 2); the spec validator exits 0 with only the pre-existing density advisory.

Budget: confirmatory pass 2, 6 credits (blocker 4, major 2, minor 0). Counted findings: 0 findings = 0 credits.

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| none | none | none | none | none | none |

PASS
