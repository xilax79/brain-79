---
type: architecture
summary: "system architecture, milestones, runtime invariants, and roadmap overview"
stability: stable
last_updated: 2026-12-26
applies_to:
  - README.md
  - USER_GUIDE.md
  - ARCHITECTURE.md
  - llms.txt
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

This document maintains a high-level summary of the repository's current architecture, active capabilities, completed milestones, and immediate roadmap status as of the Phase 22 closure (hot-path engine slices landed ahead of Phase 20; the release version is `0.25.0`, the Phase 20 distribution packaging (sdist `only-include` allowlist, single-copy wheel templates, PyPI publish workflow) and the documented yank-and-fix-forward rollback procedure landed, with materially changed feature manuals (including cross-platform, lifecycle-hooks, transitive-drift, and version-governance) carrying version `0.25.0` at their last material change).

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
| **Project Protocol Upgrade & Harness Registry** | `src/brain79/core/init_project.py` (including the v2 bidirectional pre-commit hook template with shebang-resolved stale-set interpreter (never ambient `python3`, Windows `.exe` launchers via sibling `python.exe` in both resolvers, each discarding unexecutable shebang results, lock validation before the silent no-MDT return, malformed-lock fail-closed), raw-byte hook classification, and outdated-only hook sync (read-only included; final mode original OR `0o111`)), `src/brain79/core/doctor.py`, `src/brain79/core/harnesses/`, `src/brain79/core/migration.py` | [Feature — Project upgrade, legacy wiki conditioning, multi-harness setup and doctor diagnostics](../features/project-upgrade-and-multi-harness-doctor.md) |
| **Scale Benchmark Harness** | `benchmarks/scale/*.py`, `scripts/run_scale_benchmark.py` | [Architecture — Scale benchmark harness](benchmark-harnesses.md), [Scale stress test baseline results](../topics/phase-18-scale-benchmark-results.md) |

> For the historical sequence of developmental milestones and releases, refer to [Architecture — Industrial-scale roadmap and adoption evolution](roadmap-industrial-scale.md) and [Changelog — Historical internal development milestones](../changelog/legacy-internal-releases.md).

## System invariants and invariant guards

- **Wiki primacy & hierarchical bounded routing**: long-term wiki in `.brain-79/` is the absolute source of truth over ephemeral session notes (guarded by `index_desync`, disk-reconciled `.navigation_registry.json`, `schema_version: 3` hierarchical `<section>/INDEX.md` + deterministic `<section>/INDEX-<0..f>.md` sharding and `x_*` extension keys; the current committed contract is `schema_version: 4` per ADR-025; index regeneration is timestamp-idempotent, writing only on substantive change so clean worktrees stay clean across days, with frontmatter-scoped stamp comparison and CRLF normalization).
- **External drift lockfile & hash-free Markdown**: machine-managed `digest`, `count`, and leaf `targets` live in Git-tracked `.brain-79/drift.lock` (`version: "2.0"`), protected by `brain79 merge-drift-lock` (`ADR-023`), while Markdown frontmatter remains hash-free.
- **Bundled template and root index governance**: the six `src/brain79/templates/*.md` templates are governed by `features/project-upgrade-and-multi-harness-doctor.md`, and `llms.txt` is governed here, so editing either drifts the owning article through `drift.lock`; the three edited templates state the on-demand recording scope and the Type C same-commit completion criterion, refreshed into the five generated copies by `brain79 update-project`.
- **Signature reference depth**: living manuals render real public signatures (`name(first_param, ...)`) for owned modules, keeping signature presence checks anchored in maintained prose.
- **Scoped supersession metadata**: successor ADRs carry `supersedes:` frontmatter while replaced ADRs keep `status: accepted` with a scoped Status note, so orientation cost stays zero without retiring standing clauses.
- **Zero-modification idempotence**: wiki updates strictly require real repository mutations; synthetic documentation churn is rejected.
- **Synchronous write validation**: writes to `.brain-79/` are validated against schema rules prior to disk mutation, including rejection of raw diagnostic echoes, while organizational lint flags append-only distillation scars as errors, and echo rejection also applies under force-skipped validation.
- **Distillation rules**: the writing agent must synthesize in place or reject append-only process prose, never paste raw tool output into living articles, honor decision articles never declare applies_to and roadmap*.md articles never govern other sections, and render each named public function as a signature with its parameters; `append_only_distillation_scar` and `distillation_scar_echo` enforce the scar rules mechanically.
- **Close congruence**: the committing agent updates last_updated in the same commit and follows green-close or no close, with lint and ci-check strict at exit 0 in that commit.
- **Test tiering**: development loops run `scripts/dev-test.sh` (dev tier only, gate-tier files excluded and printed); the full suite via `scripts/gate-test.sh` runs once at stage-candidate-final, once at meta-review, and in CI, with chaos/battle/scale/perf tests gate-tier by definition.
- **Code fence masking**: regex linter rules mask code blocks before scanning to eliminate false positive leakage errors.
- **Derived lexical index**: signal 2 context ranking uses the derived FTS5 BM25 index ([hot-path performance](../features/hot-path-performance.md)) when fresh, with TF-IDF fallback on any staleness.
- **MCP-subset / CLI-superset symmetry**: `MCP_TOOLS` (9 focused hot-path MCP tools) is a strict subset of `WHITELIST` (23 public CLI subcommands plus the hidden `merge-drift-lock` driver, 24 entries) per ADR-020.
- **Centralized lock isolation**: file mutexes are strictly isolated into `.brain-79/.locks/` (`_transaction.lock -> _registry.lock -> _drift_lock.lock -> _drift_manifest.lock -> INDEX.md.lock`).
- **Cross-platform determinism**: strict POSIX path serialization (`.as_posix()`), pure LF (`\n`) line endings, and segment-by-segment character casing parity across macOS, Linux, and Windows.
- **Hard Session Ripple Gate**: commits modifying code or intra-wiki targets must atomically update or verify all impacted leaf and umbrella articles.
- **Decision records carry no governance targets**: decision articles record context through `related` links instead of `applies_to` patterns, keeping the immutable audit trail outside code-target drift tracking.
- **Doctor SCHEMA parity**: `protocol_sync` warns when canonical SCHEMA keys or Allowed Enums cells diverge from the bundled template, naming each divergent key or directory inside the existing check.
- **Shared coverage universe**: lint and stats compute source coverage over one candidate universe, and SCHEMA `coverage_exclude` patterns plus nested-wiki ancestors collapse fixture and vendored false positives.
- **Lifecycle hook fail-open & loop immunity**: `--lifecycle-hook` always exits `0`, emits ASCII-safe JSON, caps `stdin` at `1 MB`, and short-circuits on active continuation or non-normal termination signals.
- **External specification contract (ADR-026)**: spec79 schema 2 is the default contract for new specifications, schema-1 specifications stay frozen and unmigrated, and the ADR-019 clauses mapped in ADR-026 are superseded only as mapped there for schema-2 specifications; its supersession table locators refer to ADR-019 as of stage base `26798d2`.

## Immediate focus and maintenance

- **Shipped (`v0.20.0`)**: phase 19 (`SPEC-019`, `ADR-024`) scale-ready on-disk contract, tail-bounded `orient()`, and format freeze—hierarchical bounded routing index (`schema_version: 3`, `index_layout: hierarchical`) with deterministic 1-hex-digit sharding above `effective_shard_threshold`, unified `SchemaConfigError` + `x_*` extension namespace + forward-compatible read-only skew (`assert_schema_writable()` fail-closed across 12 mutators), scoped `handoffs/<scope_slug>/` layout (`schema_version: 2`, `worktree_id`), lossless cross-day idempotent `brain79 migrate --apply`, and Phase 18 format-wall clearance (`H-1` refuted on `S`–`L`, `ADR-024`).
- **Shipped (`v0.21.0`)**: phase 21 product umbrella governance + `BUG-011` (`SPEC-021`, Capabilities 1-4, two-phase `migrate_wiki()`, sentinel drift tracking, cold-start product anchor in `orient()`).
- **Shipped (`v0.22.0`)**: phase 22 hot-path performance engine (prefix-bucketed `applies_to` matching, diff-scoped `ci-check`, single-pass lint, git-OID content-hash cache, visible timeouts with bounded in-process caches, stdlib FTS5 BM25 Signal 2 with TF-IDF fallback; zero committed-format change). Tier `M`/`L` budgets gate via the scoped `phase22_gating` block; the amended-floor rerun recorded 16 of 16 verdicts passing (`L` orient p95 = 3.059839s PASS and `L` lint p95 = 3.194874s PASS in `phase22-scale/results.json`; `L` distractor Recall@4 = 0.5 meets the amended 0.50 floor under `R-6.10`, see `architecture/benchmark-harnesses.md`).
- **Shipped (S5, SPEC-202612)**: session-transition feature removed before first publication; root docs and templates swept to zero occurrences outside the closed exceptions, ADR-025 supersedes ADR-002/ADR-016 and the scoped ADR-024 clauses, the feature article was retired, and the repo wiki migrated to `schema_version: 4`.
- **Documentation (Phase 20 stage 4)**: the README install section presents the PyPI commands (`uvx brain79`, `uv tool install brain79`, the optional `brain79[polyglot]` extra, `pipx install brain79`) as primary with the Git URL form as fallback only, and the limitations section publishes the Phase 18 S/M/L envelope superseded by Phase 22 M/L figures with per-tier `fixed`/`accepted` statuses for `H-3`, `H-4`, `H-5`, `H-8`. Phase 20 stage 5 bumps the release version to `0.25.0`, documents the yank-and-fix-forward rollback procedure in the same limitations section, and carries the six feature manuals materially changed at `v0.24.0` at version `0.25.0` for this release.
- **Later**: phase 23 high-throughput team operations driven by `H-7` and adoption demand follow (the wiki commit-time sync hook shipped in `v0.24.0`).

[← Back to Index](../INDEX.md)
