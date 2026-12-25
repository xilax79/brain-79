---
type: feature
summary: "prevent organic wiki degradation through frontmatter schema validation, decision leakage detection, unified lint collection, and navigation indexing"
status: shipped
version: 0.23.0
last_updated: 2026-12-23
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

The Organizational Enforcement system prevents organic quality degradation of repository wikis. It automatically enforces frontmatter metadata schemas, checks type-location consistency, blocks structural decision leakage in non-decision folders, detects oversized or non-atomic articles, identifies unfilled template placeholders in `INDEX.md`, flags unanchored governance articles, enforces target existence, prevents duplicate governance target sprawl, and cleanses temporal project management debris from living manuals, flags append-only distillation scars as errors (`append_only_distillation_scar`), and rejects raw diagnostic echoes at write time (`distillation_scar_echo`). The distillation rules bind authors to synthesize in place or reject append-only prose, never paste raw tool output, honor decision articles never declare applies_to and roadmap*.md articles never govern other sections, render each named public function as a signature with its parameters, update last_updated in the same commit, and hold green-close or no close; `guard_c_signature_missing` enforces those renderings.

## Subsystem architecture

1. **Schema & location validation (`validation.py`, `frontmatter.py`)**: enforces required fields (`type`, `last_updated`, `status`, `version`, `stability`) matching file locations, supports `SchemaConfigError` strict parsing in `load_active_schema()` on `schema_version` (`CURRENT_SCHEMA_VERSION = 4`), `index_layout` (`hierarchical`/`flat`), `index_max_lines` (`[50, 500]`), `unknown_key_policy` (`strict`/`warn`), and `merge_queue`, permits `^x_[a-z0-9_]+$` extension keys with lossless nested YAML serialization in `dump_frontmatter()`, and downgrades non-`x_*` unknown keys to `info` under `unknown_key_policy: warn` or forward-skew (`schema_version > 4`, where read-only commands succeed and all 12 mutators fail closed via `assert_schema_writable()`).
2. **Anti-sprawl governance (`validation.py`)**: `check_anti_sprawl_overlap` prevents creating redundant articles whose target files are already subsumed by an existing active article without declaring `supersedes`.
3. **Target existence & unanchored governance (`lint_organizational.py`, `session_commit.py`, `wiki.py`)**: centralizes unanchored checks via `has_non_empty_applies_to()`, `is_unanchored_governance_article()`, `unanchored_governance_message()`, `unanchored_governance_actionable()`, and `build_unanchored_batch_error()`. Enforces that active `software` `architecture/` and `features/` articles (excluding `INACTIVE_STATUSES | PRE_IMPLEMENTATION_STATUSES`) declare non-empty `applies_to` (`unanchored_governance_article`) and validates that governed files resolve to real workspace files (`applies_to_target_missing`). Under `enforcement: strict`, `commit_session()`, `write_article()` / `brain79_edit`, and `write_many_articles()` enforce `unanchored_governance_article` pre-flight parity atomically (enumerating all offending paths before any disk mutation), while `balanced`, `advisory`, `general` profile, and `force_validation_skip=True` allow writes and surface explicit `unanchored_governance_article` warnings via `check_file_health()`. The corpus-level `missing_foundational_article` check fires at info severity by default (warning only when `foundational_anchor_severity: warning` is set in SCHEMA.md); intra-wiki section wildcards may match zero files while root-wide `*.md` and `**/*.md` patterns are always rejected, and `type: product` articles carry an optional `status` enum. The `unanchored_product_article` check flags only the primary strictly active product article at that severity (secondary product articles are never flagged or force-anchored); `brain79 migrate --apply` anchors it safely by default, while `--anchor-product` opts into drift surfacing.
4. **Structural decision & tech debt leakage (`lint_organizational.py`)**: uses CommonMark code-fence masking (`_mask_code_fences`) to search for un-nested decision bullets while ignoring code examples.
5. **Unified structural + organizational lint collection (`lint.py`, `lint_organizational.py`)**: `collect_wiki_lint_results(wiki_root=None, *, workspace_index=None)` returns a typed `WikiLintResult` combining `lint_wiki` structural/link checks and `lint_organizational` checks using an optionally shared `WorkspaceIndex` so `brain79 lint` and `brain79 ci-check` share identical issue counts and status parity. `check_legacy_frontmatter_digest()` emits an `INFO`-severity `legacy_frontmatter_digest` advisory pointing to `brain79 migrate --apply` when `.brain-79/drift.lock` coexists with `.md` articles retaining `applies_to_digest` or `applies_to_count` (never failing `lint --strict`, `lint --fail-on-warnings`, or `ci-check`).
6. **Hierarchical bounded navigation registry (`navigation.py`)**: maintains `.navigation_registry.json` under `filelock` and regenerates deterministic LF-only routing tables (`is_index_path()`): under `index_layout: hierarchical` (`schema_version >= 3`), root `INDEX.md` lists section links (`<section>/INDEX.md (<N> articles)`) plus `### General` for root articles; sections exceeding `effective_shard_threshold = min(120, max(16, max_lines - 20))` shard into `<section>/INDEX-<0..f>.md` by `sha256(rel_posix)[:1]`; empty section/shard indexes are pruned atomically, while `schema_version <= 2` preserves flat `INDEX.md`. `curate.py` and `check_index_size()` honor `get_index_max_lines(wiki_root)` (`BRAIN79_INDEX_MAX_LINES` -> `SCHEMA.md` `index_max_lines` -> `150`). `orient()` inlines root `INDEX.md` only, reserves tail budget for the Mandatory Reading Manifest within `MAX_ORIENT_INLINE_CHARS`, and excludes `is_index_path()` from `rank_context_articles()` and `unread_active`. Workspace enumeration excludes the derived `.brain-79/.cache/` directory (`is_wiki_cache_path()` in `navigation.py`)..*/ Index writes are timestamp-idempotent: `regenerate_index_navigation(wiki_root: Path, *, rebuild: bool = False) -> str` renders desired indexes and writes through `_atomic_write_lf_if_changed(target: Path, content: str) -> bool`, which compares rendered content ignoring the volatile `last_updated:` line (`_index_content_signature(content: str) -> str`) and leaves matching index files untouched, so regenerating navigation on a later day no longer dirties the worktree with timestamp-only diffs.
7. **Git pre-commit hook (`init_project.py`)**: deploys `.git/hooks/pre-commit` during `brain79 init` matching `^\\.brain-79/(.*\\.md|drift\\.lock)$` to execute `brain79 lint --strict` before commits are accepted.
8. **Back-navigation convention**: standardizes footer back-links (`[← Back to Index](../INDEX.md)`) for high-connectivity graphs and seamless editor navigation.
9. **Temporal decontamination & living manual governance (`lint_organizational.py`)**: enforces rule `temporal_contamination_in_title` on living manual ontologies (`features/`, `architecture/`, `product/`), ensuring titles, summaries, and headings remain evergreen and free of temporal project management milestone tags (`Phase X`, `Sprint Y`, `WIP`), while exempting immutable audit folders and roadmaps (ADR-018).

10. **Public signature reference**: sampled public functions render with their first parameter so signature changes stay anchored in this manual.
    - `lint_organizational.py`:
      - `check_frontmatter_consistency(wiki_root, ...)`: validates required frontmatter on every article
      - `check_feature_version_bound(wiki_root, md_files, snapshot)`: enforces feature version semver bounds and package version ceiling
      - `check_type_location_mismatch(wiki_root, ...)`: validates declared type against file location
      - `check_decision_leakage(wiki_root, ...)`: detects structural decision declarations outside decision folders
      - `check_technical_debt_leakage(wiki_root, ...)`: detects technical debt declarations outside features and decisions
      - `check_article_atomicity(wiki_root, ...)`: detects oversized or non-atomic articles
      - `check_prohibited_content(wiki_root, ...)`: checks indexes for non-whitelisted headers or decision bullets
      - `check_navigation_freshness(wiki_root, ...)`: detects registry and index desync
      - `check_index_desync(wiki_root, ...)`: detects missing or stale Quick navigation links
      - `check_legacy_articles(wiki_root, ...)`: reports legacy-status articles
      - `check_force_skipped_articles(wiki_root, ...)`: reports force-skipped validation articles
      - `check_unfilled_placeholders(wiki_root, ...)`: detects unfilled template placeholders in indexes
      - `check_article_structural_sections(wiki_root, ...)`: verifies required structural sections per type
      - `check_article_backlinks(wiki_root, ...)`: verifies backlink footers on subfolder articles
      - `check_documentation_drift(wiki_root, ...)`: verifies governed articles against workspace changes
      - `is_unanchored_governance_article(meta, ...)`: reports active articles missing applies_to
      - `unanchored_governance_message(rel_path, ...)`: renders the canonical unanchored-governance diagnostic
      - `unanchored_governance_actionable(rel_path, ...)`: renders the unanchored-governance remediation hint
      - `build_unanchored_batch_error(offenders)`: builds one atomic error enumerating unanchored articles
      - `check_unanchored_governance(wiki_root, ...)`: flags active software articles missing applies_to
      - `check_applies_to_target_missing(wiki_root, ...)`: reports applies_to patterns resolving to zero files
      - `check_shared_leaf_targets(wiki_root, ...)`: flags overlapping sibling governance targets
      - `check_uncovered_source_files(wiki_root, ...)`: flags source files governed by no active article
      - `check_architectural_decision_deficit(wiki_root, ...)`: flags software wikis with articles but no active ADRs
      - `check_git_repository(wiki_root, ...)`: flags software wikis without an active git repository
      - `check_temporal_contamination(wiki_root, ...)`: flags temporal project markers in living manuals
      - `check_append_only_distillation_scar(wiki_root, ...)`: flags append-only distillation scars
      - `check_legacy_frontmatter_digest(wiki_root, ...)`: emits the legacy digest advisory when drift.lock coexists with legacy keys
      - `check_missing_foundational_articles(wiki_root, ...)`: flags corpora without foundational anchors
      - `check_unanchored_product_articles(wiki_root, ...)`: flags an unanchored primary product article
      - `lint_organizational(wiki_root, ...)`: runs all organizational health checks
      - `generate_extraction_suggestions(wiki_root, ...)`: generates extraction suggestions for index content blocks
    - `frontmatter.py`:
      - `is_non_retired(meta)`: reports whether status and stability are both non-retired
      - `is_corpus_active(meta)`: reports whether neither status nor stability is inactive
      - `is_strictly_active(meta)`: reports strict active status for drift and lint scopes
      - `clear_schema_cache()`: clears the in-memory schema cache
      - `load_active_schema(wiki_root, ...)`: loads the active schema cached by SCHEMA.md mtime
      - `assert_schema_writable(wiki_root, ...)`: fails closed when the schema version is not writable
      - `infer_type_for_path(path, ...)`: infers the expected article type from a relative path
      - `generate_frontmatter_template(target_type, ...)`: generates a frontmatter snippet for a type
      - `dump_frontmatter(meta, ...)`: serializes metadata and body with YAML frontmatter
      - `sanitize_summary(summary_text)`: reduces summary text to one clean line
      - `autofill_deterministic_fields(meta, ...)`: fills deterministic fields and strips hallucinated keys
      - `generate_document_skeleton(target_type, ...)`: generates a full document skeleton for a type
      - `normalize_backlink_footer(body, ...)`: ensures the standard backlink footer at the article tail
      - `normalize_bullet_colons(content)`: normalizes bullet colons outside bold labels to sentence case
      - `get_schema_documentation(target_type, ...)`: renders schema documentation from the active schema
      - `parse_frontmatter(content)`: parses YAML frontmatter from markdown content
      - `validate_frontmatter(meta, ...)`: validates metadata against the schema for a path
      - `validate_location_consistency(meta, ...)`: validates declared type against expected location
    - `validation.py`:
      - `resolve_wiki_rel_posix(wiki_root, ...)`: returns the POSIX wiki-relative prefix
      - `section_wildcard_dir(pattern, ...)`: returns the section dir for a pure intra-wiki wildcard
      - `is_intra_wiki_section_wildcard(pattern, ...)`: reports pure intra-wiki section wildcards
      - `is_root_wide_md_wildcard(pattern, ...)`: reports root-wide markdown wildcards
      - `select_primary_from_metas(entries, ...)`: selects the primary product anchor from parsed metas
      - `select_primary_product_anchor(wiki_root, ...)`: selects the primary product anchor from disk
      - `validate_article_content(path, ...)`: validates article content before writing
      - `check_anti_sprawl_overlap(meta, ...)`: blocks redundant articles subsumed by existing governance
      - `extract_h2_headers(content)`: extracts H2 titles with code fences masked
      - `check_missing_sections(content, ...)`: checks required H2 sections for the target type
    - `navigation.py`:
      - `is_wiki_cache_path(rel_path, ...)`: reports derived cache paths under the wiki cache directory
      - `is_index_path(rel_path, ...)`: reports canonical root, section, or sharded index files
      - `get_effective_shard_threshold(wiki_root, ...)`: returns the section threshold activating hex sharding
      - `rebuild_navigation_registry(wiki_root, ...)`: rebuilds the navigation registry deterministically from disk
      - `load_registry(wiki_root, ...)`: loads the registry, rebuilding when missing or stale
      - `extract_graph_metadata(content, ...)`: extracts applies_to, related, and outgoing links
      - `register_article(wiki_root, ...)`: registers an article in the navigation registry
      - `unregister_article(wiki_root, ...)`: removes an article from the navigation registry
      - `extract_title_and_summary(content)`: extracts the H1 title and summary text
      - `generate_quick_navigation(wiki_root, ...)`: generates the Quick navigation section grouped by section
      - `regenerate_index_navigation(wiki_root, ...)`: regenerates quick navigation in root and section indexes
      - `merge_index_files(base_path, ...)`: merges index files with the deterministic three-way driver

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
- **Decision governance**: `type: decision` articles must not declare `applies_to`; validation and lint reject the key (`decision_applies_to_forbidden`), and `brain79 migrate --apply` removes it while preserving `related` and dropping the stale lock entry.
- **Shared size predicate**: writes and lint share one size exemption predicate (exempt directories, index/schema paths, inactive statuses) and one pair of ceilings (`MAX_ARTICLE_BYTES` = 20_480 bytes); lint adds a `near_byte_ceiling` info for articles from 17408 to 20480 bytes.
- **Roadmap layering**: roadmap articles must not govern other sections through section wildcards; lint reports `roadmap_inter_section_wildcard` as an error per cross-section pattern.
- **Report truncation**: text lint reports show at most 50 entries per organizational severity section and append a `+N more` line naming the hidden remainder count.
- **Coverage exclusions**: SCHEMA.md `coverage_exclude` filters uncovered-source lint and stats coverage; it excludes `benchmarks/anti_rot/fixture/**` and `.github/workflows/**` because CI runner configuration is automation, not library source, so `applies_to` would overlap targets and churn `drift.lock`.

[← Back to Index](../INDEX.md)
