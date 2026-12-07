---
type: product
summary: deterministic AI memory and mechanical documentation protocol designed to prevent organic wiki degradation in software repositories.
last_updated: 2026-12-01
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

1. **Cold start (`brain79_orient`)**: the agent retrieves the routing table (`INDEX.md`), active handoff state with authority decay diagnostics, and inlined governing articles in a single call.
2. **Two-call session protocol**: Cold start orientation followed by single-call atomic session finalization (`brain79_session_commit`), validating transitive drift and ripple gates.
3. **Write-time validation**: Mechanical write operations validate frontmatter schemas, file locations, and target existence.
4. **Pre-commit hook & CI PR gate**: Direct editing bypasses are mechanically blocked before commit via `brain79 lint --strict`, and Pull Requests are gated via `brain79 ci-check` and the composite GitHub Action (`action.yml`).
5. **Opt-in passive lifecycle hooks**: Native `SessionStart` and `Stop` hooks for Claude Code, Antigravity, and Cursor automate cold-start orientation and drift checks before exit.
6. **Handoff continuity**: Ephemeral tactical transitions with cryptographic freshness tracking and operational purge (`brain79 handoff-purge`).
7. **Organizational enforcement**: mechanical linter detecting structural quality violations, unanchored governance, and target sprawl.
8. **Team-safe Git collaboration**: Git-tracked `.brain-79/drift.lock` with 3-way `merge-drift-lock` driver, git-ignored derived caches with deterministic rebuilds, 3-way `INDEX.md` Git merge driver, `bootstrap --auto-map`, and dual-tier `strict`/`balanced`/`advisory` enforcement.
9. **Focused MCP surface and CLI superset**: 9 hot-path MCP tools paired with the complete 27-command CLI (including `brain79 merge-drift-lock` and read-only `brain79 stats`).
10. **Language-agnostic core with polyglot AST guards**: universal Merkle drift tracking paired with built-in Python AST Guard C and optional `brain79[polyglot]` Tree-sitter verification across 10 additional parsers.

## Target users

- Development projects where an AI agent works in recurring sessions.
- Knowledge wikis with `INDEX.md` that grows uncontrollably or without structure (solved at scale via hierarchical bounded section indexes and bounded `orient()` budgets).
- Teams that require mechanical, deterministic validation of project documentation and `INDEX.md` synchronization.

---

[← Back to Index](../INDEX.md)
