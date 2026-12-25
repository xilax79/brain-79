---
type: product
summary: deterministic AI memory and mechanical documentation protocol designed to prevent organic wiki degradation in software repositories.
last_updated: 2026-12-23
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

1. **Cold start (`brain79_orient`)**: the agent retrieves the routing table (`INDEX.md`) and inlined governing articles in a single call. This article is inlined as the foundational product anchor; standing empty-section wildcards persist sentinel drift entries from day 0, including when `features/` is empty. Fresh software wikis are seeded with this article at init time (sourced-or-generic minimum skeleton), so the umbrella exists from day 0 instead of waiting for manual creation.
2. **Two-call session protocol**: cold start orientation followed by single-call atomic session finalization (`brain79_session_commit`), validating transitive drift and ripple gates.
3. **Write-time validation**: mechanical write operations validate frontmatter schemas, file locations, and target existence.
4. **Pre-commit hook & CI PR gate**: direct editing bypasses are mechanically blocked before commit via `brain79 lint --strict`, and Pull Requests are gated via `brain79 ci-check` and the composite GitHub Action (`action.yml`).
5. **Opt-in passive lifecycle hooks**: native `SessionStart` and `Stop` hooks for Claude Code, Antigravity, and Cursor automate cold-start orientation and drift checks before exit.
6. **Session summaries**: a summary-only commit writes a raw session log under `_raw/sessions/`; lasting findings are persisted as governed wiki articles (ADR-025 records the removal).
7. **Organizational enforcement**: mechanical linter detecting structural quality violations, unanchored governance, and target sprawl. Append-only distillation scars are lint errors, and raw diagnostic echoes are rejected at write time, including when organizational validation is force-skipped. Decision articles reject `applies_to` governance targets, roadmap articles cannot wildcard-govern other sections, and one shared size predicate with a near-ceiling advisory governs article growth at write and lint time. Doctor `protocol_sync` also warns by name when canonical SCHEMA keys or Allowed Enums cells diverge from the bundled template. Coverage exclusions let lint and stats share one source universe, sentence-case bullet normalization keeps article openings consistent, and derived `.cache/` state stays git-ignored and doctor-checked. Bundled protocol templates and the root `llms.txt` index are governed targets, so editing either drifts its owning manual. Living manuals render real public signatures for owned modules, keeping signature presence checks anchored in maintained prose. Successor ADRs declare scoped supersession in frontmatter while replaced decisions keep their standing clauses. Agents distill findings into maintained prose under the same rules codified in the bundled templates: synthesize in place or reject append-only process notes, never paste raw tool output into living articles, keep governance targets off decision articles and cross-section authority off roadmap*.md articles, render named public functions as a signature with its parameters, update last_updated in the same commit, and close only when lint and ci-check strict exit 0. Bundled templates also carry the test-tier rule: development loops run `scripts/dev-test.sh`, and the full suite via `scripts/gate-test.sh` runs only at stage-candidate-final, meta-review, and CI.
8. **Team-safe Git collaboration**: git-tracked `.brain-79/drift.lock` with 3-way `merge-drift-lock` driver, git-ignored derived caches with deterministic rebuilds, 3-way `INDEX.md` Git merge driver, `bootstrap --auto-map`, and dual-tier `strict`/`balanced`/`advisory` enforcement, with timestamp-idempotent index regeneration (frontmatter-scoped stamp comparison, CRLF normalization) keeping clean worktrees clean across days.
9. **Focused MCP surface and CLI superset**: 9 hot-path MCP tools paired with the complete CLI of 23 public commands plus the hidden `merge-drift-lock` driver (24 `WHITELIST` entries, including read-only `brain79 stats`).
10. **Language-agnostic core with polyglot AST guards**: universal Merkle drift tracking paired with built-in Python AST Guard C and optional `brain79[polyglot]` Tree-sitter verification across 10 additional parsers.
11. **Fast context ranking**: derived FTS5 BM25 Signal 2 over wiki articles with TF-IDF fallback (`features/hot-path-performance.md`), rebuilt only by `session_commit`.

## Target users

- Development projects where an AI agent works in recurring sessions.
- Knowledge wikis with `INDEX.md` that grows uncontrollably or without structure (solved at scale via hierarchical bounded section indexes and bounded `orient()` budgets).
- Teams that require mechanical, deterministic validation of project documentation and `INDEX.md` synchronization.

[← Back to Index](../INDEX.md)
