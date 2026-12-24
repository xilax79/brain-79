---
type: topic
summary: "tier L distractor Recall@4 ceiling under the pinned BM25 contract — field-dominance proof, ruled-out variants, and future scoring research"
status: active
last_updated: 2026-12-23
---

# Tier L distractor recall ceiling: field dominance under the pinned scoring contract

## Problem statement

- **Observed**: tier L distractor-heavy Recall@4 measures 0.50 against the original SPEC-202612-phase-22 floor of 0.60 (seed 42, 4 positive queries); tier M passes at 0.75.
- **Question**: correct an engine defect, or accept a spec-level ceiling?

## Evidence

- **Freshness ruled out**: after the harness warm-up, FTS5 fingerprints match the snapshot and BM25 engages (452-455 hits, no candidate cap); rank order equals raw BM25 order on all 4 queries.
- **Fallback ruled out**: the TF-IDF fallback ranks the expected articles 6 and 6 on the two failing queries — same failure, so this is not a BM25 wiring defect.
- **Dominance (tracing query)**: expected `features/feat-0153.md` vs distractor `features/feat-0034.md` — title 0/0, telemetry body 2/2, checkpoint body 0/2, tracing summary 1/1 body 2/2, lengths 365 vs 369 chars. The distractor is equal-or-greater in every field.
- **Dominance (archival query)**: expected `architecture/arch-0011.md` (telemetry body 4, checkpoint body 0, longest body) ranks 7; six same-summary distractors outrank it via checkpoint/title hits and shorter bodies. A coverage-first variant also leaves it at rank 7 (checked arithmetically).
- **Fixture mechanics**: distractor queries are `telemetry checkpoint {vocab[0]}`; 6-13 articles share each `vocab[0]` in summary (tracing 6, archival 7, throttle 9, consensus 13), bodies are 370-500 chars with random shared-term placement, so the expected article is sometimes strictly dominated by construction. Reaching 0.60 needs at least 3 of 4 queries in top-4; a correct engine under the pinned contract yields 2 of 4.

## Ruled out

- **Stack migration**: sqlite3 FTS5 is not the bottleneck — engagement, freshness, and candidate generation are all correct. A faster engine returns the same ordering.
- **Monotone rescoring under the pinned BM25 aggregation**: pinned BM25 yields 2/4 = 0.50 (ranks 2, 2, 6, 7), and strict field dominance prevents inverting the feat-0034/feat-0153 pair under any monotone scoring. A per-term max-field monotone variant with the pinned weights reaches 3/4 = 0.75 arithmetically on this fixture (archival flips; tracing does not), but it changes the R-5.2 pinned aggregation — see future research.
- **Coverage-first combination**: evaluated arithmetically; does not flip archival either, and would violate R-5.2 pinned pure-BM25 ranking plus the AC-13 parity oracle.

## Resolution (2026-12-17)

- **Amendment**: tier L distractor floor lowered 0.60 -> 0.50 in R-6.10/R-A6.10 and AC-18 of SPEC-202612-phase-22-hot-path-performance-engine, with this dominance evidence recorded in the spec Amendments section. Tier M floor (0.70) and all other budgets unchanged.
- **No engine change**: signal 2 stays pinned BM25 with TF-IDF fallback.

## Future research directions

- **Query/fixture redesign**: define distractor queries over the full topic vocabulary (`vocab[0]` + `vocab[1]`) so the expected article is identifiable in principle; re-baseline Phase 18 comparability explicitly if adopted.
- **Discriminative-term scoring**: drop or down-weight query terms whose corpus document frequency exceeds a threshold before the pinned BM25 MATCH (helps archival-class queries; cannot fix strict dominance alone). Per-term max-field aggregation with the pinned weights already reaches 3/4 = 0.75 on this fixture arithmetically — any such variant is an R-5.2 contract change requiring its own amendment and AC-13 oracle re-validation.
- **Hybrid semantic retrieval**: dense embeddings were deliberately removed from the Phase 23 roadmap; revisiting them is a product decision, not a bug fix. Evaluate only if distractor-class recall becomes a stated product requirement.

## References

- SPEC-202612-phase-22-hot-path-performance-engine (Amendments section, 2026-12-17 entry)
- `phase22-scale/results.json` and `phase22-scale/report.md` (committed benchmark evidence, 16/16 budgets PASS under the amended floor)
- `topics/phase-18-scale-benchmark-results.md` (pre-Phase-22 baselines: L distractor 0.50)

[← Back to Index](../INDEX.md)
