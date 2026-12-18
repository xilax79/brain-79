---
type: decision
summary: 1-call cold start orientation and deterministic 3-signal context ranking
status: accepted
date: 2026-11-02
deciders:
  - xilax
applies_to:
  - src/brain79/core/orient.py
  - src/brain79/core/context.py
  - src/brain79/core/navigation.py
related:
  - decisions/adr-008-pure-index-routing-table.md
  - architecture/roadmap-industrial-scale.md
  - decisions/adr-023-external-drift-lockfile.md
last_updated: 2026-11-27
---

# ADR-010 — Two-call session protocol: 1-call cold start orient and deterministic 3-signal context ranking

## Status

Accepted

## Context

Prior to Phase 2, an AI agent starting a session faced substantial latency and omission hazards:
1. **Turn Tax**: Cold start required 4 to 6 sequential LLM round-trips (`brain79_index` $\rightarrow$ `brain79_handoff_read` $\rightarrow$ `brain79_context` $\rightarrow$ multiple `brain79_read` calls), adding 20–40 seconds of round-trip latency.
2. **Vocabulary Mismatch & Context Omission**: Pure keyword search frequently missed governing decisions or architectural constraints when user queries used different vocabulary than ADR titles.
3. **Decoupled Handoff Banners**: Knowledge promotion warnings were easily overlooked if an agent skipped reading the full handoff text.

## Decision

We introduced the **1-Call Cold Start Protocol (`brain79_orient` / `brain79 orient`)** powered by a **3-Signal Deterministic Context Ranker**:

1. **Deterministic Path & Graph Metadata in Frontmatter**:
   - `applies_to`: Globs or paths in the workspace governed by the article.
   - `related`: Explicit cross-links to companion articles or governing ADRs.
   - `supersedes`: Explicit lineage tracking.
   - The navigation registry automatically extracts and indexes `applies_to`, `related`, and `outgoing_links`.

2. **3-Signal Context Ranking (`rank_context_articles`)**:
   - **Signal 1 (Path Matching - Highest Weight)**: Exact match or glob matching of `applies_to` against touched files.
   - **Signal 2 (Field-Weighted TF-IDF)**: Matches in `title` ($3\times$), `summary` ($2\times$), and body, deprioritizing `superseded` or `deprecated` articles.
   - **Signal 3 (1-Hop ADR Reference Expansion - Anti-Omission Guard)**: for top matched articles, active linked decisions in `decisions/` are automatically pulled into context so no agent touches a subsystem without seeing its governing decisions.

3. **Consolidated Cold-Start Response (`orient`)**:
   In a single tool call, returns:
   - Automated routing table (`INDEX.md`).
   - Active handoff state with promotion alerts.
   - Inlined full markdown content of the top governing articles.

## Consequences

- **Positive**: Cold-start latency drops from multiple rounds down to a single turn ($<20\text{ ms}$ local execution).
- **Positive**: Eliminates governing ADR omission when modifying bound source paths.
- **Positive**: Strict 1:1 symmetry preserved across MCP (`brain79_orient`) and CLI (`brain79 orient`).

> **Evolution note**: `orient()` and `navigation.py` drift-lock pruning and zero-rebuild `drift.lock` resolution were subsequently extended by [ADR-023](adr-023-external-drift-lockfile.md).

> **Evolution note**: `orient.py` (including `--agent-id` and tail-budget reservation within `MAX_ORIENT_INLINE_CHARS`), `context.py`, and `navigation.py` (`is_index_path()`, `get_effective_shard_threshold()`) were subsequently extended for hierarchical bounded routing by [ADR-024](adr-024-on-disk-format-stability-and-hierarchical-index.md).

---

SPEC-021 Stage 1 (sweep only): `orient()` git-dirty discovery now resolves `wiki_rel` dynamically via `resolve_wiki_rel_posix`; foundational banners and anchor inlining remain Stage 2.

SPEC-021 Stage 2 (Capability 3): `orient()` renders `missing_foundational_article` banners from the wiki snapshot and inlines the primary product anchor (`## 🧭 Foundational Product Anchor`) within the 64,000-char budget, degrading to a one-line pointer for oversized or budget-saturated cases; `SchemaConfigError` propagates.

Phase 22 closure (2026-12-17): documentation updated for the hot-path performance engine changes governed here (added public symbol 'def refresh_fts_index' in src/brain79/core/context.py.); digests restamped by this closure commit. See `features/hot-path-performance.md`.

Phase 22 fix-s5-c3 (2026-12-17): documentation updated for the wiki `.cache/` enumeration exclusion governed here (added public symbol 'def is_wiki_cache_path' in src/brain79/core/navigation.py.); digests restamped by this commit. See `features/hot-path-performance.md`.

SPEC-202612 S5 (2026-12-18): documentation updated for the session-transition removal governed here (orient no longer surfaces transition state; see ADR-025 and `features/session-triage-and-research-persistence.md`); digests restamped by this commit.

[← Back to Index](../INDEX.md)
