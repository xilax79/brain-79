---
type: navigation
index_kind: section
section: decisions
last_updated: 2026-12-25
---

# Decisions index

## Quick navigation

- [ADR-001 — Architecture — Dual-mode hybrid CLI and MCP server interface](adr-001-hybrid-cli.md) — dual-mode hybrid binary combining standalone CLI dispatcher with FastMCP stdio server
- [ADR-002 — Handoffs — Immutable session transition records](adr-002-immutable-handoffs.md) — tactical handoff immutability via unique timestamped files to maintain audit trail and prevent context loss
- [ADR-003 — Migration — Progressive V3 migration with legacy status default](adr-003-v3-legacy-status.md) — assigning status legacy during progressive V3 migration to preserve semantic intent without blocking adoption
- [ADR-004 — Curation — Synchronous write-time frontmatter and location validation](adr-004-strict-write-validation.md) — synchronous write-time schema validation with multi-error reporting and deterministic field auto-fill
- [ADR-005 — Linter — Code fence masking for decision and debt leakage regex rules](adr-005-fence-mask-tracking.md) — enforcing code fence masking in organizational linter to eliminate false positives in documentation examples
- [ADR-006 — Architecture — Automatic navigation regeneration, inline health checks, and partial/batch operations](adr-006-auto-navigation-and-batch-operations.md) — automatic thread-safe navigation synchronization, inline write diagnostics, and partial/batch write operations
- [ADR-007 — Navigation — Explicit frontmatter summary and article backlinks](adr-007-frontmatter-summary-and-backlink-navigation.md) — standardize explicit frontmatter summary field and footer backlink navigation convention
- [ADR-008 — Architecture — Pure automated routing table for INDEX.md](adr-008-pure-index-routing-table.md) — pure automated routing table architecture for INDEX.md and automated timestamp synchronization
- [ADR-009 — Declarative schema loading and dual built-in ontologies (mechanism vs. policy)](adr-009-declarative-schema-and-dual-ontologies.md) — decoupling validation mechanism from ontology policy with dual built-in profiles and custom folder support
- [ADR-010 — Two-call session protocol: 1-call cold start orient and deterministic 3-signal context ranking](adr-010-orient-and-3-signal-context-ranking.md) — 1-call cold start orientation and deterministic 3-signal context ranking
- [ADR-011 — Two-call session protocol: 1-call atomic session commit and section-projected batch reading](adr-011-session-commit-and-batch-reading.md) — 1-call atomic session finalization and section-projected batch reading
- [ADR-012 — Structural article quality, auto-injected backlinks, and deterministic drift detection](adr-012-structural-quality-and-drift-detection.md) — section-level structural skeletons, auto-injected backlinks, and deterministic code-to-wiki drift detection
- [ADR-013 — Architecture — Single-source semantic versioning and mechanical release governance](adr-013-versioning-and-release-governance.md) — single-source semantic versioning via Hatchling, FastMCP version handshake exposure, and automated release parity testing
- [ADR-014: Centralized lock directory isolation and cross-platform I/O normalization](adr-014-centralized-locks-and-cross-platform-io.md) — centralize file locks in .brain-79/.locks/, enforce POSIX paths, strict LF I/O, and exact-case resolution
- [ADR-015: Sentence case first policy for documentation and wiki generation](adr-015-sentence-case-first-policy.md) — enforce sentence case first across all documentation, headings, lists, and wiki generation
- [ADR-016: Handoff freshness, provenance, and authority decay](adr-016-handoff-freshness-and-authority-decay.md) — treat handoffs as perishable transition notes with authority decaying based on deterministic workspace drift
- [ADR-017: Semantic versioning calibration for pre-GA maturation](adr-017-semantic-version-calibration-for-pre-ga-maturation.md) — semantic versioning calibration to 0.7.2 for pre-GA maturation prior to public release
- [ADR-020 — Focused MCP surface and CLI superset](adr-020-focused-mcp-surface-and-cli-superset.md) — prune redundant MCP wrappers and dual-profile branching to formalize a focused 9-tool MCP surface as a strict subset of the 24-command CLI
- [ADR-021 — Passive lifecycle hooks and CI PR gate](adr-021-passive-lifecycle-hooks-and-ci-pr-gate.md) — adopt opt-in native lifecycle hooks backed by a read-only CLI CI gate and composite GitHub Action with dual-tier enforcement
- [ADR-022 — Polyglot AST guards and context budget telemetry](adr-022-polyglot-ast-guards-and-context-stats.md) — isolate optional Tree-sitter polyglot AST guards behind brain79\[polyglot\] and ship read-only brain79 stats telemetry
- [ADR-023 — External drift lockfile and hash-free Markdown frontmatter](adr-023-external-drift-lockfile.md) — relocate drift digests and per-file leaf hashes into Git-tracked .brain-79/drift.lock with a 3-way merge driver while keeping Markdown frontmatter hash-free
- [ADR-024 — On-disk format stability and hierarchical index](adr-024-on-disk-format-stability-and-hierarchical-index.md) — freeze the scale-ready v3 on-disk format (hierarchical bounded indexes, unified schema\_version and x\_\* extensions, scoped handoffs, and lossless migration)
- [ADR-025 — Removal of the session-transition feature before first publication](adr-025-session-transition-feature-removal.md) — remove the session-transition feature before first publication and supersede the scoped clauses of ADR-002, ADR-016, and ADR-024
- [ADR-026 — spec79 schema 2 contract](adr-026-spec79-schema-2-contract.md) — adopt spec79 schema 2 as the default contract for new specifications and supersede the mapped ADR-019 clauses
- [ADR-027 — Bounded retrieval hard caps, weighted expansion, and exact orient budget](adr-027-bounded-retrieval-hard-caps.md) — bounded retrieval hard caps, weighted expansion, and exact orient budget
- [ADR-028 — Feature version semantics for living manuals](adr-028-feature-version-semantics.md) — feature.version records the package version of the last material contract change to a feature manual
- [Decision — ADR-018: Living manuals, temporal decontamination, and the three-class document ontology](adr-018-living-manuals-and-temporal-decontamination.md) — architectural foundation for living manuals, temporal decontamination, Chesterton's Fence for ADRs, and epocal changelog consolidation
- [Decision — ADR-019: External feature specifications and requirements standard](adr-019-external-specs-and-requirements-standard.md) — isolate repository feature specifications in specs/ outside .brain-79/ using EARS, BDD Given/When/Then, explicit non-goals, and CI governance tests

[← Back to Index](../INDEX.md)
