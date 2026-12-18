---
type: feature
summary: "session knowledge triage (Amnesia Test), zero-code research persistence, profile-aware curation guide, path prefix normalization, and session-summary ergonomics"
status: shipped
version: 0.8.0
applies_to:
  - src/brain79/core/session_commit.py
  - src/brain79/core/curate.py
  - src/brain79/core/orient.py
  - src/brain79/core/context.py
  - src/brain79/core/wiki.py
  - src/brain79/core/bootstrap.py
  - src/brain79/core/init_project.py
related:
  - architecture/roadmap-industrial-scale.md
  - architecture/defect-backlog.md
last_updated: 2026-12-18
---

# Feature — Session knowledge triage and research persistence

## Overview

The Session Knowledge Triage and Research Persistence system guarantees that valuable knowledge produced during AI development and research sessions is never lost. It replaces git-bound no-op rules with the three-way Amnesia Test, enforces mechanical persistence guards on research sessions, normalizes redundant path prefixes, and provides native parameter ergonomics across MCP and CLI interfaces.

## Subsystem architecture (4 pillars)

### 1. The Amnesia Test (3-way session knowledge triage)
At the conclusion of each session, knowledge is triaged into three deterministic categories:
- **Type A — Ephemeral or read-only consultation**: casual interaction or read-only queries producing zero durable findings. Governed by the zero-modification rule: no wiki files are edited or invented.
- **Type B — Zero-code research, analysis, and discovery**: domain research, benchmarks, market forecasts, or strategic decisions where zero source code files changed. The distilled knowledge is the primary deliverable and must be persisted into structured wiki articles (`topics/`, `decisions/`, etc.) via `brain79_session_commit`.
- **Type C — Workspace and code mutation**: source code, tests, or configuration were modified. Governing articles (`features/`, `architecture/`, `decisions/`, `changelog/`) must be updated and committed atomically.

### 2. Summary-only session commits
A commit carrying only a `session_summary` (no writes, edits, or verified articles) succeeds on a clean working tree and writes only the raw session log; on a dirty tree the hard ripple gate still applies unchanged. The former knowledge-session rejection was retired with the removed session-transition feature (ADR-025) and is not re-implemented at any other surface.

### 3. Session-summary schema ergonomics and path tolerance
- **Summary-only commits**: a `session_summary` without writes or edits follows the behavior described in section 2; a payload carrying the retired top-level transition key is rejected before any file is written.
- **Path prefix normalization (`normalize_wiki_rel_path`) & batch ergonomics (`wiki.py`)**: strips redundant leading `.brain-79/` or `./.brain-79/` prefixes so paths passed by agents resolve seamlessly; `normalize_batch_requests()` and `format_batch_results()` power ergonomic `paths`/`requests` batch reads.

### 4. Profile-aware curation guide (`curate.py`)
`prepare_curation_guide()` inspects `load_active_schema(wiki_root)` dynamically to:
- Output profile-specific target directories (e.g. `topics/`, `entities/`, `sources/` for `general` profile vs. `features/`, `architecture/` for `software` profile).
- Exclude internal `.locks/` and `is_index_path()` files from article counts, and reflect `get_index_max_lines(wiki_root)` alongside `ensure_gitattributes()` and `orient()` tail-bounded `MAX_ORIENT_INLINE_CHARS`.
- Present the Amnesia Test decision rubric to guide the incoming agent during raw session digestion.

---

SPEC-021 Stage 1: bootstrap emits exactly one canonical `product/overview.md` block (auto-map emits none); `commit_session()` returns `advisories` for newly created feature/decision articles in headless software wikis; `prepare_curation_guide()` renders missing-foundational advisory lines and resolves `wiki_rel` dynamically.

SPEC-021 Stage 1 refinement: governed Stage 1 articles were re-distilled after the final `commit_session` typing refinement; scope is unchanged.

SPEC-021 fix-s1-c1 (F-1) distillation: governed Stage 1 articles were updated for the verified-only sentinel staging fix; scope unchanged.

SPEC-021 Stage 2: cold-start `orient()` now surfaces missing foundational anchors and bounded product-anchor inlining, so headless software wikis are visible in turn 1 without disturbing ranked-article parsing.

SPEC-202612 Stage 1 distillation: `init_project()` seeding (fresh software wikis only) is creation-time behavior in governed `init_project.py`; session triage surfaces and brownfield paths are unchanged and create no foundational articles.

Phase 22 closure (2026-12-17): documentation updated for the hot-path performance engine changes governed here (added public symbol 'def refresh_fts_index' in src/brain79/core/context.py.); digests restamped by this closure commit. See `features/hot-path-performance.md`.

[← Back to Index](../INDEX.md)
