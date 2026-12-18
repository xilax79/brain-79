---
type: architecture
summary: "high-level overview of system architecture, active milestones, runtime invariants, and roadmap"
stability: stable
last_updated: 2026-12-18
applies_to:
  - README.md
  - USER_GUIDE.md
  - ARCHITECTURE.md
  - ".brain-79/decisions/adr-*.md"
  - ".brain-79/features/*.md"
  - src/brain79/__init__.py
  - src/brain79/core/__init__.py
related:
  - architecture/roadmap-industrial-scale.md
  - decisions/adr-023-external-drift-lockfile.md
  - decisions/adr-024-on-disk-format-stability-and-hierarchical-index.md
---

# Architecture — System current state

## Overview

This document maintains a high-level summary of the repository's current architecture, active capabilities, completed milestones, and immediate roadmap status as of the Phase 22 closure (hot-path engine slices landed ahead of Phase 20; the release version is `0.23.0`).

## Active subsystem topology

| Subsystem | Core modules | Governing documentation |
|---|---|---|
| **CLI & Dispatcher** | `src/brain79/cli/dispatch.py`, `src/brain79/__main__.py` | [Feature — Standalone CLI interface](../features/cli.md), [Architecture — CLI dispatcher](dispatcher.md) |
| **FastMCP Server** | `src/brain79/server.py` | [Feature — FastMCP integration](../features/mcp-server.md), [Architecture — MCP server](mcp-server.md) |
| **3-Signal Context & Orient** | `src/brain79/core/orient.py`, `src/brain79/core/context.py` | [ADR-010](../decisions/adr-010-orient-and-3-signal-context-ranking.md), [Feature — Transitive drift detection](../features/transitive-drift-and-ripple-guards.md) |
| **Transactional Session Commit & Ripple Gate** | `src/brain79/core/session_commit.py`, `src/brain79/core/curate.py` | [ADR-011](../decisions/adr-011-session-commit-and-batch-reading.md), [Feature — Transitive drift detection](../features/transitive-drift-and-ripple-guards.md) |
| **External Drift Lockfile & AST Guards** | `src/brain79/core/drift.py`, `src/brain79/core/drift_merge.py`, `src/brain79/core/ast_guards/` | [Feature — Transitive drift detection](../features/transitive-drift-and-ripple-guards.md), [ADR-023](../decisions/adr-023-external-drift-lockfile.md) |
| **Centralized Git Layer & Team Collaboration** | `src/brain79/core/git_ops.py`, `src/brain79/core/auto_map.py`, `src/brain79/core/navigation.py`, `src/brain79/core/drift_merge.py` | [Feature — Team-safe Git collaboration and low-friction onboarding](../features/team-collaboration-and-onboarding.md) |
| **Organizational Linter & Schema Engine** | `src/brain79/core/lint.py`, `src/brain79/core/lint_organizational.py`, `src/brain79/core/validation.py`, `src/brain79/core/frontmatter.py` | [Feature — Wiki organizational enforcement](../features/organizational-enforcement.md), [ADR-018](../decisions/adr-018-living-manuals-and-temporal-decontamination.md) |
| **CI PR Gate & Lifecycle Hooks** | `src/brain79/core/ci_check.py`, `src/brain79/core/harnesses/lifecycle_hooks.py`, `action.yml` | [Feature — Passive lifecycle hooks and CI PR gate](../features/lifecycle-hooks-and-ci-gate.md), [ADR-021](../decisions/adr-021-passive-lifecycle-hooks-and-ci-pr-gate.md) |
| **Polyglot AST Guards & Context Stats** | `src/brain79/core/ast_guards/treesitter_inspector.py`, `src/brain79/core/ast_guards/polyglot.py`, `src/brain79/core/stats.py` | [Feature — Polyglot AST guards and context budget telemetry](../features/polyglot-ast-guards-and-stats.md), [ADR-022](../decisions/adr-022-polyglot-ast-guards-and-context-stats.md) |
| **Cross-Platform Lock & Scoped Context** | `src/brain79/core/locks.py`, `src/brain79/config.py` | [Feature — Cross-platform portability and centralized lock isolation](../features/cross-platform-and-lock-isolation.md), [ADR-014](../decisions/adr-014-centralized-locks-and-cross-platform-io.md) |
| **Project Protocol Upgrade & Harness Registry** | `src/brain79/core/init_project.py`, `src/brain79/core/doctor.py`, `src/brain79/core/harnesses/`, `src/brain79/core/migration.py` | [Feature — Project upgrade, legacy wiki conditioning, multi-harness setup and doctor diagnostics](../features/project-upgrade-and-multi-harness-doctor.md) |
| **Scale Benchmark Harness** | `benchmarks/scale/*.py`, `scripts/run_scale_benchmark.py` | [Architecture — Scale benchmark harness](benchmark-harnesses.md), [Scale stress test baseline results](../topics/phase-18-scale-benchmark-results.md) |

> For the historical sequence of developmental milestones and releases, refer to [Architecture — Industrial-scale roadmap and adoption evolution](roadmap-industrial-scale.md) and [Changelog — Historical internal development milestones](../changelog/legacy-internal-releases.md).

## System invariants and invariant guards

- **Wiki primacy & hierarchical bounded routing**: long-term wiki in `.brain-79/` is the absolute source of truth over ephemeral session notes (guarded by `index_desync`, disk-reconciled `.navigation_registry.json`, `schema_version: 3` hierarchical `<section>/INDEX.md` + deterministic `<section>/INDEX-<0..f>.md` sharding and `x_*` extension keys; the current committed contract is `schema_version: 4` per ADR-025).
- **External drift lockfile & hash-free Markdown**: machine-managed `digest`, `count`, and leaf `targets` live in Git-tracked `.brain-79/drift.lock` (`version: "2.0"`), protected by `brain79 merge-drift-lock` (`ADR-023`), while Markdown frontmatter remains hash-free.
- **Zero-modification idempotence**: wiki updates strictly require real repository mutations; synthetic documentation churn is rejected.
- **Synchronous write validation**: writes to `.brain-79/` are validated against schema rules prior to disk mutation.
- **Code fence masking**: regex linter rules mask code blocks before scanning to eliminate false positive leakage errors.
- **MCP-subset / CLI-superset symmetry**: `MCP_TOOLS` (9 focused hot-path MCP tools) is a strict subset of `WHITELIST` (23 public CLI subcommands plus the hidden `merge-drift-lock` driver, 24 entries) per ADR-020.
- **Centralized lock isolation**: file mutexes are strictly isolated into `.brain-79/.locks/` (`_transaction.lock -> _registry.lock -> _drift_lock.lock -> _drift_manifest.lock -> INDEX.md.lock`).
- **Cross-platform determinism**: strict POSIX path serialization (`.as_posix()`), pure LF (`\n`) line endings, and segment-by-segment character casing parity across macOS, Linux, and Windows.
- **Hard Session Ripple Gate**: commits modifying code or intra-wiki targets must atomically update or verify all impacted leaf and umbrella articles.
- **Lifecycle hook fail-open & loop immunity**: `--lifecycle-hook` always exits `0`, emits ASCII-safe JSON, caps `stdin` at `1 MB`, and short-circuits on active continuation or non-normal termination signals.

## Immediate focus and maintenance

- **Shipped (`v0.20.0`)**: Phase 19 (`SPEC-019`, `ADR-024`) scale-ready on-disk contract, tail-bounded `orient()`, and format freeze—hierarchical bounded routing index (`schema_version: 3`, `index_layout: hierarchical`) with deterministic 1-hex-digit sharding above `effective_shard_threshold`, unified `SchemaConfigError` + `x_*` extension namespace + forward-compatible read-only skew (`assert_schema_writable()` fail-closed across 12 mutators), scoped `handoffs/<scope_slug>/` layout (`schema_version: 2`, `worktree_id`), lossless cross-day idempotent `brain79 migrate --apply`, and Phase 18 format-wall clearance (`H-1` refuted on `S`–`L`, `ADR-024`).
- **Shipped (`v0.21.0`)**: Phase 21 product umbrella governance + `BUG-011` (`SPEC-021`, Capabilities 1-4, two-phase `migrate_wiki()`, sentinel drift tracking, cold-start product anchor in `orient()`).
- **Shipped (`v0.22.0`)**: Phase 22 hot-path performance engine (prefix-bucketed `applies_to` matching, diff-scoped `ci-check`, single-pass lint, git-OID content-hash cache, visible timeouts with bounded in-process caches, stdlib FTS5 BM25 Signal 2 with TF-IDF fallback; zero committed-format change). Tier `M`/`L` budgets gate via the scoped `phase22_gating` block; the amended-floor rerun recorded 16 of 16 verdicts passing (`L` orient p95 = 3.059839s PASS and `L` lint p95 = 3.194874s PASS in `phase22-scale/results.json`; `L` distractor Recall@4 = 0.5 meets the amended 0.50 floor under `R-6.10`, see `architecture/benchmark-harnesses.md`).
- **Shipped (S5, SPEC-202612)**: session-transition feature removed before first publication; root docs and templates swept to zero occurrences outside the closed exceptions, ADR-025 supersedes ADR-002/ADR-016 and the scoped ADR-024 clauses, the feature article was retired, and the repo wiki migrated to `schema_version: 4`.
- **Later (`v0.23.0`–`v0.24.0`)**: Phase 20 PyPI distribution (`v0.23.0`, unblocked by the Phase 19 format freeze) and Phase 23 high-throughput team operations (`v0.24.0`) driven by `H-7` and adoption demand follow.

---

SPEC-021 Stage 1 distillation: this umbrella now reflects the Capabilities 1-2 changes in its governed articles (one canonical product seeding block, standing empty-section wildcards with sentinel drift tracking, and info-default foundational-anchor advisories).

SPEC-021 Stage 1 refinement: governed Stage 1 articles were re-distilled after the final `commit_session` typing refinement; scope is unchanged.

SPEC-021 fix-s1-c1 (F-1) distillation: governed Stage 1 articles were updated for the verified-only sentinel staging fix; scope unchanged.

SPEC-021 Stage 2 distillation: updated to reflect Capabilities 3-4 and v0.21.0 governance in governed articles (orient anchor inlining, primary-only unanchored lint, safe migrate anchoring).

SPEC-202612 Stage 1 distillation: governed articles now reflect init-time foundational seeding in `init_project()` (fresh software wikis only, brownfield creation unchanged); scope otherwise unchanged.

Phase 22 S4 distillation: Signal 2 context ranking now uses the derived FTS5 BM25 index (`features/hot-path-performance.md`) when fresh, with TF-IDF fallback on any staleness; scope otherwise unchanged.

Phase 22 fix-s5-c3 (2026-12-17): documentation updated for the wiki `.cache/` enumeration exclusion governed here (it has unresolved drift targeting intra-wiki articles (governed file modified: .brain-79/decisions/adr-010-orient-and-3-signal-context-ranking.md).); digests restamped by this commit. See `features/hot-path-performance.md`.

SPEC-202612 fix-s5-c2 (2026-12-18): digests restamped after fix-s5-c1 governed-child wording edits (canonical 23-public-plus-hidden command counts and three-phase pipeline wording); umbrella scope and prose otherwise unchanged.

SPEC-202612 Q-1 (2026-12-18): digests restamped after the v4-scoped schema introspection change in governed `src/brain79/core/frontmatter.py` (see `decisions/adr-012-structural-quality-and-drift-detection.md`); umbrella scope and prose otherwise unchanged.

[← Back to Index](../INDEX.md)
