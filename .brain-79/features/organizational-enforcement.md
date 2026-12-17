---
type: feature
summary: "prevent organic wiki degradation through frontmatter schema validation, decision leakage detection, unified lint collection, and navigation indexing"
status: shipped
version: 0.20.0
last_updated: 2026-12-17
applies_to:
  - src/brain79/core/lint.py
  - src/brain79/core/lint_organizational.py
  - src/brain79/core/validation.py
  - src/brain79/core/frontmatter.py
  - src/brain79/core/navigation.py
  - src/brain79/core/migration.py
  - src/brain79/templates/__init__.py
related:
  - decisions/adr-004-strict-write-validation.md
  - decisions/adr-006-auto-navigation-and-batch-operations.md
  - decisions/adr-012-structural-quality-and-drift-detection.md
  - decisions/adr-018-living-manuals-and-temporal-decontamination.md
  - decisions/adr-023-external-drift-lockfile.md
  - decisions/adr-024-on-disk-format-stability-and-hierarchical-index.md
---

# Feature — Wiki organizational enforcement

## Overview

The Organizational Enforcement system prevents organic quality degradation of repository wikis. It automatically enforces frontmatter metadata schemas, checks type-location consistency, blocks structural decision leakage in non-decision folders, detects oversized or non-atomic articles, identifies unfilled template placeholders in `INDEX.md`, flags unanchored governance articles, enforces target existence, prevents duplicate governance target sprawl, and cleanses temporal project management debris from living manuals.

## Subsystem architecture

1. **Schema & location validation (`validation.py`, `frontmatter.py`)**: enforces required fields (`type`, `last_updated`, `status`, `version`, `stability`) matching file locations, supports `SchemaConfigError` strict parsing in `load_active_schema()` on `schema_version` (`CURRENT_SCHEMA_VERSION = 3`), `index_layout` (`hierarchical`/`flat`), `index_max_lines` (`[50, 500]`), `unknown_key_policy` (`strict`/`warn`), `handoff_layout` (`scoped`/`flat`), and `merge_queue`, permits `^x_[a-z0-9_]+$` extension keys with lossless nested YAML serialization in `dump_frontmatter()`, and downgrades non-`x_*` unknown keys to `info` under `unknown_key_policy: warn` or forward-skew (`schema_version > 3`, where read-only commands succeed and all 12 mutators fail closed via `assert_schema_writable()`).
2. **Anti-sprawl governance (`validation.py`)**: `check_anti_sprawl_overlap` prevents creating redundant articles whose target files are already subsumed by an existing active article without declaring `supersedes`.
3. **Target existence & unanchored governance (`lint_organizational.py`, `session_commit.py`, `wiki.py`)**: centralizes unanchored checks via `has_non_empty_applies_to()`, `is_unanchored_governance_article()`, `unanchored_governance_message()`, `unanchored_governance_actionable()`, and `build_unanchored_batch_error()`. Enforces that active `software` `architecture/` and `features/` articles (excluding `INACTIVE_STATUSES | PRE_IMPLEMENTATION_STATUSES`) declare non-empty `applies_to` (`unanchored_governance_article`) and validates that governed files resolve to real workspace files (`applies_to_target_missing`). Under `enforcement: strict`, `commit_session()`, `write_article()` / `brain79_edit`, and `write_many_articles()` enforce `unanchored_governance_article` pre-flight parity atomically (enumerating all offending paths before any disk mutation), while `balanced`, `advisory`, `general` profile, and `force_validation_skip=True` allow writes and surface explicit `unanchored_governance_article` warnings via `check_file_health()`.
4. **Structural decision & tech debt leakage (`lint_organizational.py`)**: uses CommonMark code-fence masking (`_mask_code_fences`) to search for un-nested decision bullets while ignoring code examples.
5. **Unified structural + organizational lint collection (`lint.py`, `lint_organizational.py`)**: `collect_wiki_lint_results()` returns a typed `WikiLintResult` combining `lint_wiki` structural/link checks and `lint_organizational` checks using an optionally shared `WorkspaceIndex` so `brain79 lint` and `brain79 ci-check` share identical issue counts and status parity. `check_legacy_frontmatter_digest()` emits an `INFO`-severity `legacy_frontmatter_digest` advisory pointing to `brain79 migrate --apply` when `.brain-79/drift.lock` coexists with `.md` articles retaining `applies_to_digest` or `applies_to_count` (never failing `lint --strict`, `lint --fail-on-warnings`, or `ci-check`).
6. **Hierarchical bounded navigation registry (`navigation.py`)**: maintains `.navigation_registry.json` under `filelock` and regenerates deterministic LF-only routing tables (`is_index_path()`): under `index_layout: hierarchical` (`schema_version >= 3`), root `INDEX.md` lists section links (`<section>/INDEX.md (<N> articles)`) plus `### General` for root articles; sections exceeding `effective_shard_threshold = min(120, max(16, max_lines - 20))` shard into `<section>/INDEX-<0..f>.md` by `sha256(rel_posix)[:1]`; empty section/shard indexes are pruned atomically, while `schema_version <= 2` preserves flat `INDEX.md`. `curate.py` and `check_index_size()` honor `get_index_max_lines(wiki_root)` (`BRAIN79_INDEX_MAX_LINES` -> `SCHEMA.md` `index_max_lines` -> `150`). `orient()` inlines root `INDEX.md` only, reserves tail budget for the Mandatory Reading Manifest within `MAX_ORIENT_INLINE_CHARS`, and excludes `is_index_path()` from `rank_context_articles()` and `unread_active`.
7. **Git pre-commit hook (`init_project.py`)**: deploys `.git/hooks/pre-commit` during `brain79 init` matching `^\\.brain-79/(.*\\.md|drift\\.lock)$` to execute `brain79 lint --strict` before commits are accepted.
SPEC-021 Stage 1: `missing_foundational_article` fires at info severity by default (warning only via `foundational_anchor_severity: warning` in SCHEMA.md); intra-wiki section wildcards may match zero files while root-wide `*.md`/`**/*.md` patterns are always rejected; `type: product` gained the optional `status` enum.

SPEC-021 Stage 2: `unanchored_product_article` flags only the primary strictly-active product article at `foundational_anchor_severity` (info default); `migrate --apply` anchors it safely by default and `--anchor-product` opts into drift surfacing.

8. **Back-navigation convention**: standardizes footer back-links (`[← Back to Index](../INDEX.md)`) for high-connectivity graphs and seamless editor navigation.
9. **Temporal decontamination & living manual governance (`lint_organizational.py`)**: enforces rule `temporal_contamination_in_title` on living manual ontologies (`features/`, `architecture/`, `product/`), ensuring titles, summaries, and headings remain evergreen and free of temporal project management milestone tags (`Phase X`, `Sprint Y`, `WIP`), while exempting immutable audit folders and roadmaps (ADR-018).

## Commands and tools

| Interface | Command / tool | Description |
|---|---|---|
| CLI | `brain79 lint [--strict] [--suggest-extract] [--format json]` | Run organizational linter |
| CLI | `brain79 navigate [--regenerate]` | Query or sync navigation registry |
| MCP | `brain79_lint()` | Run organizational health scan via MCP |

## Usage examples

```bash
# Run strict linter in CI or pre-commit hook
brain79 lint --strict --format json

# Get extraction suggestions for oversized INDEX.md
brain79 lint --suggest-extract
```

## Index synchronization check

- `check_index_desync()` (`index_desync` rule) compares on-disk indexable `.md` files against `INDEX.md` `## Quick navigation` links and flags missing or stale entries (blocking under `lint --strict`, remediated with `brain79 navigate --regenerate --rebuild`).

## Known edge cases

- Force skip flag (`--force-validation-skip` or `force_validation_skipped: true`) bypasses write-time validation, but surfaces as `force_skipped_article` (and `unanchored_governance_article` when applicable) warning in `brain79 lint` and `check_file_health()`.

---

Phase 22 closure (2026-12-17): `check_applies_to_target_missing` changed signature in `lint_organizational.py` for the hot-path performance engine; this article was updated and its digests restamped by the closure commit. See `features/hot-path-performance.md`.

Phase 22 fix-s5-c3 (2026-12-17): documentation updated for the wiki `.cache/` enumeration exclusion governed here (added public symbol 'def is_wiki_cache_path' in src/brain79/core/navigation.py.); digests restamped by this commit. See `features/hot-path-performance.md`.

[← Back to Index](../INDEX.md)
