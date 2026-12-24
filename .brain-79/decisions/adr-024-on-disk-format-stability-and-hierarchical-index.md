---
type: decision
summary: "freeze the scale-ready v3 on-disk format (hierarchical bounded indexes, unified schema_version and x_* extensions, scoped handoffs, and lossless migration)"
status: accepted
date: 2026-12-01
deciders:
  - xilax79
related:
  - decisions/adr-008-pure-index-routing-table.md
  - decisions/adr-009-declarative-schema-and-dual-ontologies.md
  - decisions/adr-014-centralized-locks-and-cross-platform-io.md
  - decisions/adr-016-handoff-freshness-and-authority-decay.md
  - decisions/adr-023-external-drift-lockfile.md
supersedes:
  - decisions/adr-008-pure-index-routing-table.md
last_updated: 2026-12-22
---

# ADR-024 — On-disk format stability and hierarchical index

## Status

Accepted (2026-12-01), with the scoped session-transition clauses superseded by ADR-025 (2026-12-18): the `handoff_layout` key, scoped transition discovery and layout, and the `handoffs/**` gitattributes rule. All other clauses of this ADR stand.

## Context

Phase 18 empirical stress testing (`topics/phase-18-scale-benchmark-results.md`) proved that a flat `INDEX.md` is the sole on-disk format wall blocking public PyPI distribution:
1. At 50 articles (`S`), flat `INDEX.md` consumes 28.9% of `orient()` payload; at 500 articles (`L`), it hits 523 lines / 73.1% share, fails `lint --strict`, and collapses `inlined_articles` to 1.
2. `SCHEMA.md` and `handoffs/` lacked forward-compatible `schema_version` negotiation, universal `x_*` extension keys, and collision-free multi-agent/worktree handoff scoping.
3. Conversely, Phase 18 empirically refuted hypothesis `H-6`: `.brain-79/drift.lock` v2.0 + `brain79-drift-lock` completed 200 concurrent PR merges on `M` with 0 unresolved conflicts, proving `drift.lock` sharding is unnecessary.

## Decision

1. **Frozen committed `.brain-79/` contract (`schema_version: 3`)**:
   - **Hierarchical routing indexes**: root `INDEX.md` (`index_kind: root`, `### General` for root articles), unsharded `<section>/INDEX.md` (`index_kind: section`), and deterministic 1-hex-digit sharded `<section>/INDEX-<0..f>.md` (`index_kind: shard` via `sha256(rel_posix)[:1]`) when section count exceeds `effective_shard_threshold = min(120, max(16, max_lines - 20))`.
   - **`SCHEMA.md` v3 & `x_*` extensions**: `CURRENT_SCHEMA_VERSION = 3` declares `index_layout: hierarchical`, `unknown_key_policy: strict`, `handoff_layout: scoped`, optional `index_max_lines`, and reserved `merge_queue`; `^x_[a-z0-9_]+$` keys (scalar, list, or nested mapping) are universally permitted and preserved losslessly.
   - **Single-file `drift.lock` v2.0**: retained as a single Git-tracked JSON file; `drift.lock` sharding is explicitly rejected based on the Phase 18 empirical refutation of `H-6`.
   - **Scoped `handoffs/` (`schema_version: 2`)**: `.brain-79/handoffs/<scope_slug>/handoff-<YYYY-MM-DD-HHMMSS-mmm>-<rand4>.md` with strict `[a-z0-9_-]{1,64}` sanitization, linked-worktree `worktree_id` (`wt-<12-hex>`), and recency-sorted recursive discovery.
   - **Git attributes & ignore rules**: depth-bounded `.brain-79/.gitattributes` (`INDEX.md`, `*/INDEX.md`, `*/INDEX-[0-9a-f].md`, `drift.lock`, `_raw/** !merge`, `handoffs/** !merge`) and `.brain-79/.gitignore` (`!drift.lock` after `*.lock`).
2. **Compatibility and migration policy**:
   - **Dual-read guarantee**: `schema_version: 2` flat wikis and flat handoffs remain fully operational across read, write, lint, `ci-check`, and `orient` for at least two minor releases.
   - **Forward-compatibility**: when `schema_version > CURRENT_SCHEMA_VERSION`, read-only commands succeed (`exit 0`) with a forward-skew notice and downgrade non-`x_*` unknown keys to `info`, while all 12 mutators fail closed (`exit 1`) via `assert_schema_writable()`.
   - **Lossless idempotent migration**: `brain79 migrate` defaults to dry-run; `brain79 migrate --apply` upgrades v2 to v3 losslessly (preserving `drift.lock`, flat handoffs, `x_*` keys, and custom extensions) and is strictly byte-identical on subsequent runs.

## Consequences

- **Positive**: eliminates the `INDEX.md` scale wall across `S`–`XL`, enables collision-free multi-agent/worktree handoffs, and freezes a forward-compatible on-disk contract prior to PyPI distribution.
- **Negative**: older binaries accessing a `schema_version: 3` repository operate in read-only mode until upgraded.

---

[← Back to Index](../INDEX.md)
