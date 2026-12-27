---
type: architecture
summary: project roadmap covering completed foundation (phases 0-19 and v0.20.0) and prioritized evolution (phases 20-23)
stability: stable
applies_to:
  - docs/wiki-quality-plan-implementation.md
related:
  - decisions/adr-009-declarative-schema-and-dual-ontologies.md
  - decisions/adr-010-orient-and-3-signal-context-ranking.md
  - decisions/adr-011-session-commit-and-batch-reading.md
  - decisions/adr-012-structural-quality-and-drift-detection.md
  - decisions/adr-013-versioning-and-release-governance.md
  - decisions/adr-014-centralized-locks-and-cross-platform-io.md
  - decisions/adr-015-sentence-case-first-policy.md
  - decisions/adr-016-handoff-freshness-and-authority-decay.md
  - decisions/adr-017-semantic-version-calibration-for-pre-ga-maturation.md
  - decisions/adr-018-living-manuals-and-temporal-decontamination.md
  - decisions/adr-019-external-specs-and-requirements-standard.md
  - decisions/adr-020-focused-mcp-surface-and-cli-superset.md
  - decisions/adr-021-passive-lifecycle-hooks-and-ci-pr-gate.md
  - decisions/adr-022-polyglot-ast-guards-and-context-stats.md
  - decisions/adr-023-external-drift-lockfile.md
  - features/version-governance.md
  - features/cross-platform-and-lock-isolation.md
  - features/session-triage-and-research-persistence.md
  - features/transitive-drift-and-ripple-guards.md
  - features/project-upgrade-and-multi-harness-doctor.md
  - features/team-collaboration-and-onboarding.md
  - features/lifecycle-hooks-and-ci-gate.md
  - features/polyglot-ast-guards-and-stats.md
  - topics/v0-13-0-navigation-registry-and-lint-defects.md
  - topics/phase-16-anti-rot-benchmark-results.md
  - topics/phase-18-scale-benchmark-results.md
  - architecture/benchmark-harnesses.md
last_updated: 2026-12-23
---

# Architecture — Industrial-scale roadmap and adoption evolution

## Overview

This document tracks the engineering and product roadmap of `brain-79`.

`brain-79` is a mechanical implementation of Andrej Karpathy's **LLM-wiki** pattern. Instead of dumping everything into one huge `CLAUDE.md` file or relying on opaque vector databases, the AI maintains a structured Markdown wiki inside `.brain-79/` guarded by mechanical linters, SHA-256 Merkle drift tracking, and atomic MCP/CLI tools. Organizational lint flags distillation scars.

In accordance with **ADR-017 (Pre-GA Semantic Version Calibration)**, `brain-79` stays pre-GA (`0.y.z`). Each completed phase increments the minor version (`y` in `x.y.z`). No phase bumps to `v1.0.0`; the project owner alone decides when `1.0.0` happens, and no document may imply otherwise.

Per **ADR-019**, upcoming phase specifications are authored under `specs/` outside `.brain-79/` using `specs/TEMPLATE.md` and distilled into `.brain-79/` living manuals upon completion.

---

## Completed foundation (phases 0–19)

Shipped capabilities live in `.brain-79/features/` living manuals, `.brain-79/changelog/`, and archived specs under `specs/archive/`.

| Range | Version | Summary and key references |
|---|---|---|
| Phases 0–6.6 | Pre-`v0.8.0` | Pure `INDEX.md`, declarative `SCHEMA.md`, 1-call `orient()` + 3-signal ranker, atomic `session_commit`, structural lint, Hatchling semver, `.locks/` isolation, session triage, and handoff freshness (ADR-008 through ADR-016). |
| Phases 6.7–6.8 | `v0.8.0`–`v0.8.1` | Merkle drift tracking, DAG ripple, Hard Session Ripple Gate, Anti-Sprawl, living manuals (`<= 20 KB`), and temporal decontamination (ADR-018; [v0-8-0.md](../changelog/v0-8-0.md), [v0-8-1.md](../changelog/v0-8-1.md)). |
| Phases 7–9 | `v0.9.0`–`v0.10.0` | Managed `AGENTS.md` blocks, `SCHEMA.md` v2, multi-harness setup (`agy` plugin, `doctor`), `uv tool` install, Diátaxis docs, chaos fuzzing, and multi-OS gauntlet ([v0-9-0.md](../changelog/v0-9-0.md), [v0-10-0.md](../changelog/v0-10-0.md)). |
| Phases 10–12 | `v0.11.0`–`v0.13.1` | Core refactoring (`OrderedFileLock`, `git_ops`, `ast_guards`, `ProjectContext`), native client harnesses, git-ignored caches, 3-way `INDEX.md` merge driver, `bootstrap --auto-map`, enforcement tiers, and registry/version-skew fixes ([team-collaboration-and-onboarding.md](../features/team-collaboration-and-onboarding.md), [v0-13-1.md](../changelog/v0-13-1.md)). |
| Phase 13 | `v0.14.0` | MCP surface pruning: focused 9-tool `MCP_TOOLS` subset of CLI superset (ADR-020; [v0-14-0.md](../changelog/v0-14-0.md)). |
| Phase 14 | `v0.15.0` | Passive lifecycle hooks (`SessionStart`/`Stop`), read-only `brain79 ci-check` PR gate, and composite `action.yml` (ADR-021; [lifecycle-hooks-and-ci-gate.md](../features/lifecycle-hooks-and-ci-gate.md)). |
| Phase 15 | `v0.16.0` | Optional `brain79[polyglot]` Tree-sitter AST Guard C (10 parsers) and read-only `brain79 stats` (ADR-022; [polyglot-ast-guards-and-stats.md](../features/polyglot-ast-guards-and-stats.md)). |
| Phase 16 | `v0.17.0` | Longitudinal anti-rot release gate (`PASS` 7/7: `0.0%` rot, `100.0%` coverage, `24/24` blind recall) plus `SPEC-202611` ergonomics ([phase-16-anti-rot-benchmark-results.md](../topics/phase-16-anti-rot-benchmark-results.md), [v0-17-0.md](../changelog/v0-17-0.md)). |
| Phase 17 | `v0.18.0` | Git-tracked `.brain-79/drift.lock` v2.0, hash-free Markdown frontmatter, `brain79 merge-drift-lock` (27 CLI commands, 9 MCP tools), zero-diff `verified_articles`, and Guard C two-pass baseline resolver (ADR-023; [v0-18-0.md](../changelog/v0-18-0.md)). |
| Phase 18 | `v0.19.0` | Scale stress test harness (`benchmarks/scale/`, multi-OS Tier `S` CI smoke) and empirical `H-1`–`H-8` baseline diagnosis confirming `INDEX.md` format wall, `O(articles x files)` glob wall, `H-5` retrieval drop, and `H-8` silent timeout while refuting `H-6` lockfile contention ([phase-18-scale-benchmark-results.md](../topics/phase-18-scale-benchmark-results.md), [benchmark-harnesses.md](benchmark-harnesses.md), [v0-19-0.md](../changelog/v0-19-0.md)). |
| Phase 19 | `v0.20.0` | Scale-ready on-disk contract and format freeze: hierarchical bounded routing index (`schema_version: 3`), tail-bounded `orient()`, deterministic section sharding, unified `x_*` & forward-compat schema guard, scoped `handoffs/`, lossless `migrate --apply`, `ADR-024`, and `H-1` refutation on `S`–`L` ([adr-024-on-disk-format-stability-and-hierarchical-index.md](../decisions/adr-024-on-disk-format-stability-and-hierarchical-index.md), [v0-20-0.md](../changelog/v0-20-0.md), archived `specs/archive/phase-19-scale-ready-on-disk-contract-and-format-freeze.md`). |
| Phase 21 | `v0.21.0` | Product umbrella governance and foundational anchors (`BUG-011`; [v0-21-0.md](../changelog/v0-21-0.md)). |
| Phase 22 | `v0.22.0` | Hot-path performance engine shipped ahead of Phase 20 (`phase22_gating` 16/16 PASS under the amended floor; [v0-22-0.md](../changelog/v0-22-0.md)). |

---

## Strategic evolution roadmap (`v0.21.0` onward)

```
+-----------------------------------------------------------------------------------+
| Phase 19 (P0): Scale-ready on-disk contract and format freeze (v0.20.0)           | [x] Shipped (v0.20.0)
+-----------------------------------------------------------------------------------+
| Phase 20 (P1): Automated PyPI distribution via Trusted Publishers (v0.25.0)       | [x] Shipped and published to PyPI (`v0.25.0`; live demo `uv tool install brain79` verified 2026-12-26)
+-----------------------------------------------------------------------------------+
| Phase 21 (P1): Product umbrella governance + BUG-011 anchors (v0.21.0)            | [x] Shipped (v0.21.0)
+-----------------------------------------------------------------------------------+
| Phase 22 (P2): Hot-path performance engine (v0.22.0)                              | [x] Shipped ahead of Phase 20 (`v0.22.0` at release)
+-----------------------------------------------------------------------------------+
| Phase 23 (P2): High-throughput team operations (v0.24.0)                          | [ ] Conditional (H-7 + adoption demand)
+-----------------------------------------------------------------------------------+
| Deferred backlog (demand-driven only): report/graph                               | [ ] Deferred
+-----------------------------------------------------------------------------------+
| Release 1.0.0: owner-decided; not tied to any phase                               | [ ] Undated
+-----------------------------------------------------------------------------------+
```

### Priority order and rationale

| Priority | Milestone | Target version | Primary objective |
|---|---|---|---|
| **P0** | Phase 19 | `v0.20.0` | Land the hierarchical routing index and forward-compatible schema contract, then freeze the on-disk format before public distribution. |
| **P1** | Phase 20 | `v0.23.0` | Publish `brain79` to PyPI once Phase 19 clears the format-requiring walls and opens the Phase 18 gate. |
| **P1** | Phase 21 | `v0.21.0` | Anchor `type: product` articles as umbrella nodes and surface missing foundational anchors (`BUG-011`) without breaking existing strict wikis. |
| **P2** | Phase 22 | `v0.22.0` | Eliminate the `O(articles x files)` `applies_to` bottleneck, diff-scope `ci-check`, fix silent `handoff_freshness.py` timeouts, and add git-ignored FTS5 + OID caches. |
| **P2** | Phase 23 | `v0.24.0` | Support merge-queue throughput of 1,000+ PRs per week and parallel agents on the frozen Phase 19 contract (`H-7` hub patterns and adoption demand). |

### Ordering rule: format before distribution

PyPI moves after the scale work because code inspection shows a wall that requires an on-disk format change: `INDEX.md` fails strict lint above **126 articles** across 6 sections (`DEFAULT_INDEX_MAX_LINES = 150`, max override 500 lines / 476 articles), and `orient` hits a zero-inlining cliff once `INDEX.md` plus alerts approach `MAX_ORIENT_INLINE_CHARS = 64_000`. Fixing this alters the committed layout of `.brain-79/`. Shipping that change after public adoption would force breaking migrations on early adopters.

The split rule for every Phase 18 finding:

- **Requires an on-disk format change** (committed files, frontmatter rules, `SCHEMA.md` keys, merge-driver contracts, `.gitattributes`/`.gitignore`, `handoffs/` layout): must land in Phase 19, before Phase 20.
- **Fixable inside the engine** (algorithms, timeout tuning, git-ignored derived caches): ships in Phase 22 ahead of Phase 20, zero committed-format change.

Pre-GA semantic versioning (ADR-017) permits breaking changes in `0.y.z`, but the project chooses not to rely on it once the package is public.

---

## Phase 20 (`v0.23.0`) — PyPI distribution (P1)

Goal: eliminate raw Git URL installation friction once the on-disk format is frozen.

- **Entry gate**: phase 18 report shows PyPI gate `OPEN` on the release candidate and Phase 19 is shipped.
- **Automated PyPI Trusted Publishers**: configure GitHub Actions OIDC release workflow publishing `brain79` (including the `[polyglot]` extra metadata) to PyPI, enabling `uvx brain79`, `uv tool install brain79`, `uv tool install "brain79[polyglot]"`, and `pipx install brain79`.
- **Known limits**: publish the measured performance envelope and any accepted non-format limits in `README.md`.

---

## Phase 23 (`v0.24.0`) — High-throughput team operations (P2, conditional)

Goal: sustain agent-driven merge queues of 1,000+ PRs per week without wiki contention or quality loss, using **zero new committed file formats or Markdown syntax** beyond the frozen Phase 19 contract.

- **Per-agent session scoping (cancelled)**: removed before first publication (ADR-025); summaries persist as raw logs under `_raw/sessions/`.
- **Merge-queue automation**: composite GitHub Action and operational playbooks for high-throughput merge queues (built strictly on the Phase 19 committed/derived contract without altering `.brain-79/` formats post-PyPI).
- **Hub-article contention control**: operational patterns and `auto_map` heuristics that keep high-level articles umbrella-scoped over feature manuals (Phase 21) rather than hot-edited on every PR, without introducing custom Markdown transclusion syntax.
- **LLM curation quality at scale**: multi-session LLM benchmark measuring wiki inflation, redundancy, and hub degradation over hundreds of agent PRs (the quality dimension excluded from Phase 18).
- **Boundary with episodic memory**: document integration patterns for external episodic stores (agent traces, failed attempts) outside Git, keeping `.brain-79/` canonical.

---

## Deferred backlog (demand-driven only)

These items are excluded from active phases until real user adoption demonstrates concrete need:

- **Human-facing observability (`brain79 report` / `graph`)**: terminal and Mermaid coverage graphs, deferred as non-critical nice-to-have.
- **Type-checker trial (`ty` report-only)**: non-blocking side-by-side `ty check` in CI to measure the diagnostic delta against the current `mypy` gate; adoption decision deferred until after Phase 22, while `mypy` remains frozen in the Phase 20/22 spec verification commands.
- **Explicitly removed — local dense embeddings & MCP Code Mode**: dropped from the roadmap; local embeddings contradict `brain-79`'s zero-vector-DB thesis, and Code Mode adds latency/round-trips and native Rust sandbox overhead (`pydantic-monty`) on top of an already compact ~2K-token two-call MCP surface.

The autonomous wiki-quality improvement plan and its E1–E4 performance review are recorded in `docs/wiki-quality-plan-implementation.md` and `docs/multi-orchestration-performance-review-2026-12.md`.

---

## Feasibility note: evolution vs. rewrite

Every active milestone is achievable **incrementally on the existing Python codebase** (`src/brain79/`) without rewriting from scratch:

- **Phase 10 seams**: `core/git_ops.py`, `core/ast_guards/`, `core/harnesses/`, `create_mcp_server()`, and `ProjectContext` isolate every extension point needed by Phases 14–23.
- **Zero-dependency core preserved**: Tree-sitter polyglot AST stays isolated behind `brain79[polyglot]`, keeping base installation fast and portable.
- **Distribution fallback**: if non-Python developer adoption stalls after PyPI due to Python/uv prerequisites, a thin wrapper (`npx` over `uvx` or Homebrew formula) solves distribution without rewriting the core engine.

[← Back to Index](../INDEX.md)
