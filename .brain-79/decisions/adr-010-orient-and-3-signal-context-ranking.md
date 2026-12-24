---
type: decision
summary: 1-call cold start orientation and deterministic 3-signal context ranking
status: accepted
date: 2026-11-02
deciders:
  - xilax
related:
  - decisions/adr-008-pure-index-routing-table.md
  - architecture/roadmap-industrial-scale.md
  - decisions/adr-023-external-drift-lockfile.md
last_updated: 2026-12-23
---

# ADR-010 — Two-call session protocol: 1-call cold start orient and deterministic 3-signal context ranking

## Status

Accepted

## Context

Prior to Phase 2, an AI agent starting a session faced substantial latency and omission hazards:
1. **Turn Tax**: cold start required 4 to 6 sequential LLM round-trips (`brain79_index` $\rightarrow$ `brain79_handoff_read` $\rightarrow$ `brain79_context` $\rightarrow$ multiple `brain79_read` calls), adding 20–40 seconds of round-trip latency.
2. **Vocabulary Mismatch & Context Omission**: pure keyword search frequently missed governing decisions or architectural constraints when user queries used different vocabulary than ADR titles.
3. **Decoupled Handoff Banners**: knowledge promotion warnings were easily overlooked if an agent skipped reading the full handoff text.

## Decision

We introduced the **1-Call Cold Start Protocol (`brain79_orient` / `brain79 orient`)** powered by a **3-Signal Deterministic Context Ranker**:

1. **Deterministic Path & Graph Metadata in Frontmatter**:
   - `applies_to`: Globs or paths in the workspace governed by the article.
   - `related`: Explicit cross-links to companion articles or governing ADRs.
   - `supersedes`: Explicit lineage tracking.
   - The navigation registry automatically extracts and indexes `applies_to`, `related`, and `outgoing_links`.

2. **3-Signal Context Ranking (`rank_context_articles`)**:
   - **Signal 1 (Path Matching - Highest Weight)**: exact match or glob matching of `applies_to` against touched files.
   - **Signal 2 (Field-Weighted TF-IDF)**: matches in `title` ($3\times$), `summary` ($2\times$), and body, deprioritizing `superseded` or `deprecated` articles. Workspace enumeration excludes the derived `.brain-79/.cache/` directory (`is_wiki_cache_path()`), so derived caches never rank as articles, and `context.py` refreshes the derived FTS5 index via `refresh_fts_index()` when sessions commit article writes.
   - **Signal 3 (1-Hop ADR Reference Expansion - Anti-Omission Guard)**: for top matched articles, active linked decisions in `decisions/` are automatically pulled into context so no agent touches a subsystem without seeing its governing decisions.

3. **Consolidated Cold-Start Response (`orient`)**:
   In a single tool call, returns:
   - Automated routing table (`INDEX.md`).
   - Active handoff state with promotion alerts.
   - Inlined full markdown content of the top governing articles. Git-dirty discovery resolves `wiki_rel` dynamically via `resolve_wiki_rel_posix`; `orient()` renders `missing_foundational_article` banners from the wiki snapshot and inlines the primary product anchor within the 64,000-char budget (degrading to a one-line pointer for oversized or budget-saturated cases), propagates `SchemaConfigError`, and no longer surfaces session-transition state (ADR-025).

## Consequences

- **Positive**: cold-start latency drops from multiple rounds down to a single turn ($<20\text{ ms}$ local execution).
- **Positive**: eliminates governing ADR omission when modifying bound source paths.
- **Positive**: strict 1:1 symmetry preserved across MCP (`brain79_orient`) and CLI (`brain79 orient`).

> **Evolution note**: `orient()` and `navigation.py` drift-lock pruning and zero-rebuild `drift.lock` resolution were subsequently extended by [ADR-023](adr-023-external-drift-lockfile.md).

> **Evolution note**: `orient.py` (including `--agent-id` and tail-budget reservation within `MAX_ORIENT_INLINE_CHARS`), `context.py`, and `navigation.py` (`is_index_path()`, `get_effective_shard_threshold()`) were subsequently extended for hierarchical bounded routing by [ADR-024](adr-024-on-disk-format-stability-and-hierarchical-index.md).

[← Back to Index](../INDEX.md)
