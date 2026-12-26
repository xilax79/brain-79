---
type: product
summary: deterministic AI memory and mechanical documentation protocol designed to prevent organic wiki degradation in software repositories.
last_updated: 2026-12-26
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

1. **Cold start (`brain79_orient`)**: one call returns the routing table (`INDEX.md`) and inlined governing articles. This article is the foundational product anchor; standing empty-section wildcards persist sentinel drift entries from day 0, even when `features/` is empty. Fresh software wikis seed it at init (sourced-or-generic skeleton), so the umbrella exists from day 0.
2. **Two-call session protocol**: cold-start orientation followed by atomic session finalization (`brain79_session_commit`), validating transitive drift and ripple gates.
3. **Write-time validation**: mechanical write operations validate frontmatter schemas, file locations, and target existence.
4. **Pre-commit hook & CI PR gate**: direct editing bypasses are mechanically blocked before commit via `brain79 lint --strict`, and Pull Requests are gated via `brain79 ci-check` and the composite GitHub Action (`action.yml`). The v2 hook also runs a read-only stale-set check that blocks governed changes committed without their wiki update under strict enforcement (warn under balanced/advisory), delegating enforcement to the schema loader via the `brain79` shebang interpreter (never ambient `python3`, with Windows `.exe` launchers resolving via the sibling `python.exe` in both resolvers, each discarding unexecutable shebang results; bash early no-ops only for env-bypass, staged-wiki, and lock-absent skips; lock validation precedes the silent no-MDT return); `BRAIN79_SKIP_WIKI_CHECK=1` skips only that check; this shipped in `v0.24.0`, and materially changed feature manuals carry version `0.25.0`. Doctor reports one `hook status:` token; init/update-project sync upgrades only outdated stock hooks (final mode original mode OR `0o111`) and preserves locally-modified, third-party, and non-regular hooks.
5. **Opt-in passive lifecycle hooks**: native `SessionStart` and `Stop` hooks for Claude Code, Antigravity, and Cursor automate cold-start orientation and drift checks before exit.
6. **Session summaries**: a summary-only commit writes a raw session log under `_raw/sessions/`; lasting findings are persisted as governed wiki articles (ADR-025 records the removal).
7. **Organizational enforcement**: linter detecting structural violations, unanchored governance, and target sprawl. Distillation scars are lint errors; raw diagnostic echoes are rejected at write time even when validation is force-skipped. Decision articles reject `applies_to` targets, roadmap articles cannot wildcard-govern other sections, and one shared size predicate with near-ceiling advisory governs growth at write and lint. Doctor `protocol_sync` warns by name on SCHEMA key/Allowed Enums divergence from the bundled template. Coverage exclusions share one lint/stats source universe; sentence-case normalization keeps openings consistent; derived `.cache/` stays git-ignored and doctor-checked. Bundled templates and root `llms.txt` are governed targets, so editing either drifts its manual. Living manuals render real public signatures, anchoring presence checks in prose. Successor ADRs declare scoped supersession; replaced decisions keep standing clauses. Agents distill into maintained prose under the bundled-template rules: synthesize in place or reject append-only notes, never paste raw tool output into living articles, keep governance off decision articles and cross-section authority off roadmap*.md, render public functions as signatures with parameters, update last_updated in the same commit, and close only when lint and ci-check strict exit 0. Templates also carry the test-tier rule: `scripts/dev-test.sh` for loops; `scripts/gate-test.sh` only at stage-candidate-final, meta-review, and CI; they scope on-demand recording to summaries and session-closing records and make same-commit governing-article updates a Type C completion criterion.
8. **Team-safe Git collaboration**: git-tracked `.brain-79/drift.lock` with 3-way `merge-drift-lock` driver, git-ignored derived caches with deterministic rebuilds, 3-way `INDEX.md` Git merge driver, `bootstrap --auto-map`, and dual-tier `strict`/`balanced`/`advisory` enforcement, with timestamp-idempotent index regeneration (frontmatter-scoped stamp comparison, CRLF normalization) keeping clean worktrees clean across days.
9. **Focused MCP surface and CLI superset**: 9 hot-path MCP tools paired with the CLI of 23 public commands plus the hidden `merge-drift-lock` driver (24 `WHITELIST` entries, including read-only `brain79 stats`).
10. **Language-agnostic core with polyglot AST guards**: universal Merkle drift tracking with built-in Python AST Guard C and optional `brain79[polyglot]` verification across 10 more parsers. Built distributions ship each template once; `v0.25.0` adds PyPI distribution with its rollback procedure.
11. **Fast context ranking**: derived FTS5 BM25 Signal 2 over wiki articles with TF-IDF fallback (`features/hot-path-performance.md`), rebuilt only by `session_commit`.

## Target users

- Development projects where an AI agent works in recurring sessions.
- Knowledge wikis whose `INDEX.md` grows without structure (solved by hierarchical bounded indexes and bounded `orient()`).
- Teams that require mechanical, deterministic validation of project documentation and `INDEX.md` synchronization.

[← Back to Index](../INDEX.md)
