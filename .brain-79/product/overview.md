---
type: product
summary: deterministic AI memory and mechanical documentation protocol designed to prevent organic wiki degradation in software repositories.
last_updated: 2026-12-18
applies_to:
  - .brain-79/SCHEMA.md
  - ".brain-79/features/*.md"
  - src/brain79/__init__.py
---

# Brain-79 — Product vision

Deterministic AI memory and mechanical documentation protocol designed to prevent organic wiki degradation in software repositories.

## Problem

LLMs maintain wikis that degrade organically:
- They prefer writing to `INDEX.md` (visible) instead of creating articles in subfolders (correct).
- They inline decisions and technical debt instead of structuring them in dedicated folders.
- They lose history and context between development sessions.
- Manual documentation validation is tedious, error-prone, and inconsistent.

## Solution

`brain-79` is an **AI memory protocol** that enforces mechanical organization:

1. **Cold start (`brain79_orient`)**: the agent retrieves the routing table (`INDEX.md`) and inlined governing articles in a single call.
2. **Two-call session protocol**: Cold start orientation followed by single-call atomic session finalization (`brain79_session_commit`), validating transitive drift and ripple gates.
3. **Write-time validation**: Mechanical write operations validate frontmatter schemas, file locations, and target existence.
4. **Pre-commit hook & CI PR gate**: Direct editing bypasses are mechanically blocked before commit via `brain79 lint --strict`, and Pull Requests are gated via `brain79 ci-check` and the composite GitHub Action (`action.yml`).
5. **Opt-in passive lifecycle hooks**: Native `SessionStart` and `Stop` hooks for Claude Code, Antigravity, and Cursor automate cold-start orientation and drift checks before exit.
6. **Session summaries**: a summary-only commit writes a raw session log under `_raw/sessions/`; lasting findings are persisted as governed wiki articles (ADR-025 records the removal).
7. **Organizational enforcement**: mechanical linter detecting structural quality violations, unanchored governance, and target sprawl.
8. **Team-safe Git collaboration**: Git-tracked `.brain-79/drift.lock` with 3-way `merge-drift-lock` driver, git-ignored derived caches with deterministic rebuilds, 3-way `INDEX.md` Git merge driver, `bootstrap --auto-map`, and dual-tier `strict`/`balanced`/`advisory` enforcement.
9. **Focused MCP surface and CLI superset**: 9 hot-path MCP tools paired with the complete CLI of 23 public commands plus the hidden `merge-drift-lock` driver (24 `WHITELIST` entries, including read-only `brain79 stats`).
10. **Language-agnostic core with polyglot AST guards**: universal Merkle drift tracking paired with built-in Python AST Guard C and optional `brain79[polyglot]` Tree-sitter verification across 10 additional parsers.
11. **Fast context ranking**: derived FTS5 BM25 Signal 2 over wiki articles with TF-IDF fallback (`features/hot-path-performance.md`), rebuilt only by `session_commit`.

## Target users

- Development projects where an AI agent works in recurring sessions.
- Knowledge wikis with `INDEX.md` that grows uncontrollably or without structure (solved at scale via hierarchical bounded section indexes and bounded `orient()` budgets).
- Teams that require mechanical, deterministic validation of project documentation and `INDEX.md` synchronization.

---

SPEC-021 Stage 1 distillation: this umbrella now reflects the Capabilities 1-2 changes in its governed articles (one canonical product seeding block, standing empty-section wildcards with sentinel drift tracking, and info-default foundational-anchor advisories).

SPEC-021 Stage 1 refinement: governed Stage 1 articles were re-distilled after the final `commit_session` typing refinement; scope is unchanged.

SPEC-021 fix-s1-c1 (F-1) distillation: governed Stage 1 articles were updated for the verified-only sentinel staging fix; scope unchanged.

SPEC-021 shipped in v0.21.0: this umbrella governs `features/*.md` from day 0 (empty-section sentinel included), and `orient()` inlines it as the foundational product anchor on cold start.

SPEC-202612 shipped in v0.21.0: fresh software wikis are seeded with this product article at `brain79 init` time (sourced-or-generic minimum skeleton), so the umbrella exists from day 0 instead of waiting for manual creation.

Phase 22 closure (2026-12-17): this umbrella article was restamped by the closure commit after its governed feature articles (including `features/cross-platform-and-lock-isolation.md`) were updated for the hot-path performance engine, so the full `features/*.md` umbrella tree is drift-clean again. See `features/hot-path-performance.md`.

SPEC-202612-phase-22 shipped in v0.22.0: the hot-path performance engine landed ahead of Phase 20; this umbrella's governance is unchanged.

Phase 22 fix-s5-c3 (2026-12-17): documentation updated for the wiki `.cache/` enumeration exclusion governed here (it has unresolved drift targeting intra-wiki articles (governed file modified: .brain-79/features/organizational-enforcement.md).); digests restamped by this commit. See `features/hot-path-performance.md`.

SPEC-202612 fix-s5-c2 (2026-12-18): digests restamped after fix-s5-c1 governed-child wording edits (canonical 23-public-plus-hidden command counts and three-phase pipeline wording); umbrella scope and prose otherwise unchanged.

Release mechanics (2026-12-18): `v0.23.0` shipped the session-transition removal; this umbrella's governance is unchanged and digests are restamped by this commit.

[← Back to Index](../INDEX.md)
