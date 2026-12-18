---
spec_id: SPEC-019
title: Scale-ready on-disk contract and format freeze
target_version: 0.20.0
status: implemented
owner: xilax79
last_updated: 2026-12-04
related_wiki:
  - architecture/roadmap-industrial-scale.md
  - architecture/current-state.md
  - architecture/dispatcher.md
  - architecture/mcp-server.md
  - topics/phase-18-scale-benchmark-results.md
  - architecture/benchmark-harnesses.md
  - features/organizational-enforcement.md
  - features/team-collaboration-and-onboarding.md
  - decisions/adr-025-session-transition-feature-removal.md
  - features/project-upgrade-and-multi-harness-doctor.md
  - features/transitive-drift-and-ripple-guards.md
  - features/lifecycle-hooks-and-ci-gate.md
  - features/polyglot-ast-guards-and-stats.md
  - features/cli.md
  - decisions/adr-008-pure-index-routing-table.md
  - decisions/adr-009-declarative-schema-and-dual-ontologies.md
  - decisions/adr-014-centralized-locks-and-cross-platform-io.md
  - decisions/adr-016-handoff-freshness-and-authority-decay.md
  - decisions/adr-023-external-drift-lockfile.md
target_wiki:
  - decisions/adr-024-on-disk-format-stability-and-hierarchical-index.md
  - features/organizational-enforcement.md
  - decisions/adr-025-session-transition-feature-removal.md
  - features/team-collaboration-and-onboarding.md
  - features/project-upgrade-and-multi-harness-doctor.md
  - features/transitive-drift-and-ripple-guards.md
  - features/lifecycle-hooks-and-ci-gate.md
  - features/polyglot-ast-guards-and-stats.md
  - features/cli.md
  - architecture/dispatcher.md
  - architecture/benchmark-harnesses.md
  - architecture/roadmap-industrial-scale.md
  - architecture/current-state.md
  - changelog/v0-20-0.md
---

# SPEC-019 — Scale-ready on-disk contract and format freeze

## Problem statement and goal

Phase 18 empirical stress testing (`topics/phase-18-scale-benchmark-results.md`) proved that flat `INDEX.md` is the sole on-disk format wall blocking public PyPI distribution (Phase 20):

- At Tier `S` (50 articles), flat `INDEX.md` already consumes **28.9%** of `orient()` payload (`6,326 B`, breaching the `<= 25%` budget).
- At Tier `M` (120 articles), it reaches **143 lines / 31.8%** share (7 lines below `DEFAULT_INDEX_MAX_LINES = 150`).
- At Tier `L` (500 articles), it hits **523 lines / 60.6 KB / 73.1% share** (`lint_clean = False`, `orient_tokens = 20,025 > 16,000`, and `inlined_articles` collapses to `1`).
- Conversely, Phase 18 refuted `H-6`: `.brain-79/drift.lock` v2.0 + `brain79-drift-lock` completed 200 concurrent PR merges on `M` with `0` unresolved conflicts, `0.0%` `re_verified_share`, and `432`–`861 PRs/h` throughput, proving `drift.lock` sharding is unnecessary.

In addition, three latent on-disk format rigidities must be resolved before freezing the public contract:

1. `SCHEMA.md` and `handoffs/` lack forward-compatible version negotiation and unknown-key extension semantics (`frontmatter_unknown_key` hard-rejects additive keys from newer versions, `dump_frontmatter()` corrupts nested YAML mappings/lists into Python `repr` strings, `load_active_schema()` errors are silently swallowed by callers, and `get_index_max_lines()` ignores `SCHEMA.md`'s `index_max_lines`).
2. `handoffs/` uses a flat millisecond-timestamped directory (`handoffs/handoff-YYYY-MM-DD-HHMMSS-mmm.md`) that risks filename collisions and ambiguous `"latest"` resolution under parallel agents/worktrees, while `handoff_freshness.py:343` (`handoff_path.parent.parent`), `handoff.py:653` (`iterdir()`), and `doctor.py:608` (`glob("*.md")`) hardcode depth-1 flat paths.
3. No formal format-stability ADR or golden compatibility test suite pins the committed `.brain-79/` contract across minor releases.

**Goal**: Land every scale-required committed on-disk format change—hierarchical bounded index routing with deterministic section sharding, unified forward-compatible `schema_version` and `x_*` extension policy, multi-agent/worktree-ready `handoffs/` layout, lossless idempotent `brain79 migrate --apply`, and `ADR-024`—so all Phase 18 format-requiring walls (`S:index_share`, `L:orient_tokens`, `L:lint_clean`) clear on `S`–`L` and the on-disk format is frozen prior to Phase 20 (PyPI).

## Non-goals (out of scope)

- **No `drift.lock` sharding**: `H-6` was empirically refuted on 200 concurrent PR merges; `.brain-79/drift.lock` v2.0 remains a single Git-tracked file per ADR-023.
- **No Phase 22 engine optimizations**: Do NOT implement the `O(articles x files)` `applies_to` prefix index, diff-scoped `ci-check`, git-ignored `(git_blob_oid -> content_sha256)` cache, `handoff_freshness.py` incremental digest rewrite, or SQLite FTS5 BM25 index (those require zero committed format changes and belong to Phase 22).
- **No Phase 21 product umbrella governance or `BUG-011`**: Do NOT add `missing_foundational_article` or default `type: product` umbrella seeding here.
- **No Phase 23 runtime merge-queue orchestration**: Phase 19 freezes the opt-in `SCHEMA.md` (`merge_queue`) and `handoffs/` on-disk schema slots that Phase 23 will consume, without implementing merge-queue GitHub Actions or per-agent scheduling loops.
- **No new runtime dependencies or MCP surface expansion**: `MCP_TOOLS` remains fixed at 9 tools per ADR-020; CLI `WHITELIST` remains 27 subcommands; zero new core dependencies.
- **No mass backlink rewrites**: Existing article footers (`[← Back to Index](../INDEX.md)` or active `backlink_label`) remain valid and untouched.

## Dependencies

- **Shipped Phase 17 (`v0.18.0`, ADR-023)**: `.brain-79/drift.lock` v2.0, `brain79 merge-drift-lock`, `_drift_lock.lock` in `LOCK_HIERARCHY`, and `migrate_wiki()`.
- **Shipped Phase 18 (`v0.19.0`, `SPEC-018`)**: `benchmarks/scale/` stress harness used to verify exit criteria across `S`, `M`, and `L`.
- **Internal seams**: `core/navigation.py`, `core/validation.py`, `core/frontmatter.py`, `core/lint.py`, `core/lint_organizational.py`, `core/orient.py`, `core/stats.py`, `core/handoff.py`, `core/handoff_freshness.py`, `core/init_project.py`, `core/migration.py`, `core/doctor.py`, `core/session_commit.py`, `core/drift.py`, `core/context.py`, `core/wiki.py`, `core/ci_check.py`, `core/curate.py`, `core/locks.py`, `cli/dispatch.py`, `server.py`.
- **External / optional**: None (zero-dependency core).

## Constraints and invariants

- **Versioning**: Pre-GA minor versioning per [ADR-017](../.brain-79/decisions/adr-017-semantic-version-calibration-for-pre-ga-maturation.md).
- **Concurrency and cross-platform I/O**: Strict `LOCK_HIERARCHY` (`_transaction.lock -> _registry.lock -> _drift_lock.lock -> _drift_manifest.lock -> INDEX.md.lock`), atomic LF-only temp+replace writes, POSIX paths (`.as_posix()`), and exact-case resolution per [ADR-014](../.brain-79/decisions/adr-014-centralized-locks-and-cross-platform-io.md).
- **CLI and MCP symmetry**: `MCP_TOOLS == 9` strict subset of CLI `WHITELIST == 27` per [ADR-001](../.brain-79/decisions/adr-001-hybrid-cli.md), [ADR-020](../.brain-79/decisions/adr-020-focused-mcp-surface-and-cli-superset.md), and [symmetry.md](../.brain-79/architecture/symmetry.md).
- **Exit codes**: POSIX exit codes (`0`, `1`, `2`, `3`, `130`) per [dispatcher.md](../.brain-79/architecture/dispatcher.md).
- **Documentation style**: Sentence case and living manual caps (`<= 400` lines / `<= 20 KB`) per [ADR-015](../.brain-79/decisions/adr-015-sentence-case-first-policy.md) and [ADR-018](../.brain-79/decisions/adr-018-living-manuals-and-temporal-decontamination.md).
- **Pure index invariant**: Root `INDEX.md`, section indexes (`<section>/INDEX.md`), and section shards (`<section>/INDEX-<hex>.md`) are 100% machine-generated routing tables per [ADR-008](../.brain-79/decisions/adr-008-pure-index-routing-table.md).
- **Dual-read backward compatibility**: Existing `schema_version: 2` repositories (flat `INDEX.md` + flat `handoffs/handoff-*.md`) MUST continue passing read, write, lint, `ci-check`, and `orient` with zero forced migration for at least two minor releases.
- **Atomic transactional rollback**: `session_commit()` Pass 3 and `write_many_articles()` MUST snapshot root `INDEX.md` and every existing `<section>/INDEX*.md` file and restore them via atomic temp+replace (unlinking newly created index files) upon Pass 3 failure.

## Open questions

All open questions MUST be resolved (`[x]`) before `owner` transitions this specification from `draft` to `approved`. Agents MUST NOT implement a `draft` specification.

- [x] **Q-1 — Default `index_layout` for `brain79 init` (`schema_version: 3`)**: **Decision (2026-12-01, `xilax79`)**: default to `index_layout: hierarchical` on `schema_version: 3` (`brain79 init` and `brain79 migrate --apply`), while preserving `index_layout: flat` in dual-read for `schema_version <= 2` and explicit `index_layout: flat` overrides.
- [x] **Q-2 — Large-section sharding strategy (`> effective_shard_threshold` articles in one section)**: **Decision (2026-12-01, `xilax79`)**: deterministic 1-hex-digit hash sharding (`sha256(rel_posix)[:1]` → `<section>/INDEX-<0..f>.md`) above `effective_shard_threshold = min(120, max(16, max_lines - 20))` articles, keeping a single alphabetical `<section>/INDEX.md` for every section at or below threshold.
- [x] **Q-3 — Unknown frontmatter key policy**: **Decision (2026-12-01, `xilax79`)**: `x_*` extension keys universally permitted on all document types (preserved across lint, write validation, and migration), non-`x_*` unknown keys rejected under `unknown_key_policy: strict` (default), automatic forward-version soft-downgrade to `info` when `schema_version > CURRENT_SCHEMA_VERSION`, and opt-in `unknown_key_policy: warn` in `SCHEMA.md`.
- [x] **Q-4 — Handoff scoping default (`handoff_layout: scoped`)**: **Decision (2026-12-01, `xilax79`)**: write new handoffs under `.brain-79/handoffs/<scope_slug>/handoff-<YYYY-MM-DD-HHMMSS-mmm>-<rand4>.md` (`schema_version: 2`) while keeping existing flat `handoffs/*.md` files in place via non-destructive dual-read without moving them during `migrate --apply`.
- [x] **Q-5 — Section index visibility in `orient()`**: **Decision (2026-12-01, `xilax79`)**: inline root `INDEX.md` only (~1–2 KB) alongside ranked governing articles (agents read `<section>/INDEX.md` on demand), guaranteeing `index_share <= 10%` across `S`, `M`, `L`, and `XL`.

## Requirements (EARS)

### Capability 1 — Hierarchical bounded routing index and deterministic section sharding

- **R-1.1**: THE system SHALL expose a single canonical classifier `is_index_path(rel_path: str | Path) -> bool` that normalizes input via `normalize_wiki_rel_path(str(rel_path)).lstrip("/")` (converting Windows `\` to `/`, stripping any leading `.brain-79/` or `./`), rejects `..` segments, and matches exact regex `^(?:INDEX\.md|(?!(?:_raw|handoffs|\.)[^/]*/)[^/]+/INDEX(?:-[0-9a-f])?\.md)$` (root `"INDEX.md"`, section `"<section>/INDEX.md"`, and lowercase hex shard `"<section>/INDEX-<0..f>.md"` strictly 1 directory deep). Every wiki subsystem (`navigation.py`, `validation.py`, `frontmatter.py`, `lint.py`, `lint_organizational.py`, `orient.py`, `stats.py`, `context.py`, `drift.py`, `handoff_freshness.py`, `wiki.py`, `session_commit.py`, `ci_check.py`, `migration.py`, `doctor.py`, `curate.py`) SHALL delegate index detection to `is_index_path()`.
- **R-1.2**: WHERE `index_layout: hierarchical` is active (default for `schema_version >= 3`), WHEN `regenerate_index_navigation()` runs, THE navigation engine SHALL write deterministic LF-only routing files conforming to the following frozen on-disk format:
  1. **Root `INDEX.md`**: frontmatter (`type: navigation`, `index_kind: root`, `last_updated: <YYYY-MM-DD>`), existing preamble (`# Project index` and note lines), and `## Quick navigation` (the sole H2, satisfying `INDEX_ALLOWED_H2`). Under `## Quick navigation`:
     - Non-empty folder sections appear sorted alphabetically by section directory name (`architecture`, `changelog`, `decisions`, `features`, `product`, `topics`, plus any `custom_types` directory) as one bullet each using the exact parseable syntax: `- [<SectionTitle>](<section>/INDEX.md) (<N> articles) — <section_description>` (using singular `1 article` when `N == 1`; `<section_description>` comes from a built-in table for standard sections or `"custom section (<section>)"` for `custom_types`).
     - Any root-level indexable articles (`section == "root"`, having no parent folder) appear under a `### General` subheading directly inside root `INDEX.md` as `- [<title>](<filename>.md) — <summary>` sorted by title.
     - Leaf articles inside folders are NEVER listed directly in root `INDEX.md`.
  2. **Unsharded section `<section>/INDEX.md`** (when section article count `<= effective_shard_threshold`, where constant `DEFAULT_SECTION_SHARD_THRESHOLD = 120` is clamped dynamically to `min(120, max(16, get_index_max_lines(wiki_root) - 20))`): frontmatter (`type: navigation`, `index_kind: section`, `section: <section>`, `last_updated: <YYYY-MM-DD>`), H1 `# <SectionTitle> index`, H2 `## Quick navigation`, alphabetical leaf bullets `- [<title>](<filename>.md) — <summary>` (section-relative link target), and footer backlink `[<active_backlink_label>](../INDEX.md)` honoring `SCHEMA.md`'s `backlink_label`.
  3. **Sharded section hub `<section>/INDEX.md` and shard `<section>/INDEX-<hex>.md`** (when section article count `> effective_shard_threshold`):
     - `<section>/INDEX.md` has frontmatter (`type: navigation`, `index_kind: section_hub`, `section: <section>`, `last_updated: <YYYY-MM-DD>`), H1 `# <SectionTitle> index`, H2 `## Quick navigation`, one bullet per non-empty shard sorted `0`..`f`: `- [Shard <hex>](INDEX-<hex>.md) (<N> articles)` (singular `1 article`), and footer backlink `[<active_backlink_label>](../INDEX.md)`.
     - Each non-empty shard `<section>/INDEX-<hex>.md` (partitioned by `sha256(rel_posix_path)[:1]`, where `rel_posix_path` is relative to `.brain-79/`, e.g., `"features/auth.md"`) has frontmatter (`type: navigation`, `index_kind: shard`, `section: <section>`, `shard: "<hex>"`, `last_updated: <YYYY-MM-DD>`), H1 `# <SectionTitle> index (shard <hex>)`, H2 `## Quick navigation`, alphabetical leaf bullets `- [<title>](<filename>.md) — <summary>`, and footer backlink `[<active_backlink_label>](../INDEX.md)`.
  4. **Pruning and locking**: `regenerate_index_navigation()` SHALL remove any stale `<section>/INDEX.md` or `<section>/INDEX-<hex>.md` whose section/shard became empty (or when transitioning between unsharded and sharded), executing all index writes/deletes atomically via temp+replace under the single `INDEX.md.lock` rank (preserving `LOCK_HIERARCHY` unchanged).
- **R-1.3**: WHILE `index_layout: flat` is active (default for `schema_version <= 2` or explicit `SCHEMA.md` override), THE navigation engine SHALL preserve the exact flat `INDEX.md` format (dual-read and dual-write) without generating section or shard sub-indexes.
- **R-1.4**: THE validation, linting, and core wiki engines SHALL enforce hierarchical index integrity and zero cross-module leakage:
  1. `get_index_max_lines(wiki_root: Path | None = None)` SHALL resolve line limits with strict precedence: valid `BRAIN79_INDEX_MAX_LINES` env var (`[50, 500]`) → valid `SCHEMA.md` frontmatter `index_max_lines` (`[50, 500]`) → `DEFAULT_INDEX_MAX_LINES` (`150`). `curate.py` status summaries SHALL report `get_index_max_lines(wiki_root)` rather than hardcoded `150`.
  2. `check_index_size()` and `validate_article_content()` SHALL validate every existing `is_index_path()` file independently against `get_index_max_lines(wiki_root)`, `INDEX_ALLOWED_H2` (`{"Quick navigation"}`), and prohibited decision/TD content rules.
  3. `collect_wiki_lint_results()` (`lint.py`) SHALL seed BFS orphan traversal strictly from root `"INDEX.md"` ONLY (never from `<section>/INDEX.md` or `<section>/INDEX-<hex>.md`), so any unlinked section or shard index is flagged as an orphan.
  4. `check_index_desync()` and `check_navigation_freshness()` SHALL traverse the full reachable index hierarchy (root → section → shard, validating link sets rather than strict count parity so concurrent count deltas cannot cause false-positive `ci-check` failures) in `hierarchical` mode, and root `INDEX.md` in `flat` mode.
  5. Every non-index article pipeline SHALL exclude `is_index_path()` files:
     - `drift.py`: never match `is_index_path()` files in `applies_to` globs (e.g., `.brain-79/features/*.md` must ignore `features/INDEX*.md`).
     - `lint_organizational.py`: exclude `is_index_path()` from all 12 article-only checks (`check_frontmatter_consistency` leaf rules, `decision_leakage`, `technical_debt_leakage`, `article_atomicity`, `temporal_contamination`, `check_article_backlinks`, `unanchored_governance_article`, `shared_target_in_leaf_article`, `architectural_decision_deficit`, `uncovered_source_files`, `legacy_frontmatter_digest`, `required_sections`).
     - `frontmatter.py`: `validate_location_consistency()` SHALL require `type: navigation` for every `is_index_path()`; `normalize_backlink_footer()` and `autofill_deterministic_fields()` SHALL treat `is_index_path()` as navigation files (skipping article backlink/summary auto-fill).
     - `context.py` & `orient.py`: exclude `is_index_path()` from TF-IDF ranking (`rank_context_articles`) and `unread_active` listings (`orient.py:382`).
     - `wiki.py`: treat `is_index_path()` as `is_special` in `write_article()`, `write_many_articles()`, `check_file_health()`, `_extract_linked_adrs_hint()`, AND exclude `is_index_path()` from `list_articles()` and `search_articles()` (preserving clean article-only discovery; root/section indexes remain directly readable via `read_article()`).
     - `stats.py`, `ci_check.py`, `handoff_freshness.py`, `migration.py`, `doctor.py`: exclude `is_index_path()` from governed article counts, ephemeral PR diff checks, `compute_wiki_digest()` + `changed_wiki_articles`, article migration loops (Paso A–D), and unmigrated-article checks.
- **R-1.5**: WHEN `session_commit()` Pass 3 OR `write_many_articles()` executes `regenerate_index_navigation()`, THE transaction engine SHALL snapshot root `INDEX.md` and every existing `<section>/INDEX*.md` file prior to regeneration; IF `regenerate_index_navigation()` raises `OSError`, `TimeoutError`, or `filelock.Timeout` (explicitly superseding legacy `AC-10.4` soft-degradation on I/O/lock faults, while preserving soft-degradation only for non-fatal unexpected non-I/O diagnostics if needed—or rolling back on all Pass 3 index errors with Exit `3` on I/O/lock errors), THEN THE transaction engine SHALL restore all snapshotted index files via atomic temp+replace and unlink every newly created `<section>/INDEX*.md` file before surfacing the error.
- **R-1.6**: WHEN Git invokes `brain79 navigate --merge-driver %O %A %B`, THE 3-way merge driver (`merge_index_files()`) SHALL:
  1. Auto-detect index format from frontmatter/body (`flat`, `root`, `section`, `section_hub`, `shard`), handling empty `%O` (concurrent `add/add` creation of a new `<section>/INDEX*.md`) via deterministic union merge.
  2. Fail closed with exit `1` (preserving Git conflict markers) on incompatible format transitions (e.g., `ours` is unsharded `section` while `theirs` is `section_hub` after concurrently crossing `effective_shard_threshold`) or conflicting preamble lines.
  3. Reconcile root/hub article counts additively using the 3-way delta formula `max(0, base_n + (ours_n - base_n) + (theirs_n - base_n))` on the canonical `(<N> article[s])` token (defaulting `base_n = 0` on empty `%O`), preventing stale-count loss when concurrent branches add equal numbers of articles.
  4. Resolve disk re-extraction paths (`_reextract_entry_from_disk`) by prepending frontmatter `section:` when merging section-relative links (`auth.md` → `<section>/auth.md`) because Git does not pass `%P`.
  5. Configure `.brain-79/.gitattributes` in `init_project` / `update_project` / `migrate --apply` with exact depth-bounded rules (preserving literal `INDEX.md merge=brain79-index` for backward test compatibility):
     ```gitattributes
     INDEX.md merge=brain79-index
     */INDEX.md merge=brain79-index
     */INDEX-[0-9a-f].md merge=brain79-index
     drift.lock merge=brain79-drift-lock
     _raw/** !merge
     handoffs/** !merge
     ```
- **R-1.7**: WHEN `orient()` runs on a `hierarchical` wiki, THE orientation engine SHALL inline root `INDEX.md` (never bulk-inlining section/shard index bodies) alongside ranked governing articles, AND `brain79 stats --format json` SHALL keep `stats["context_budget"]["full_wiki_chars"] == total_chars + index_chars` while adding `index_layout`, `section_index_count`, and `max_index_file_lines` under `stats["wiki"]`.

### Capability 2 — Unified `schema_version` and forward-compatible frontmatter contract

- **R-2.1**: THE schema engine SHALL define integer constants `CURRENT_SCHEMA_VERSION = 3` (for `SCHEMA.md`), `MIN_SUPPORTED_SCHEMA_VERSION = 1`, and `CURRENT_HANDOFF_SCHEMA_VERSION = 2` (for `handoffs/`), and `init_project()` / `update_project()` / `SCHEMA.md` / `SCHEMA_GENERAL.md` templates SHALL emit `schema_version: 3` with `index_layout: hierarchical`, `unknown_key_policy: strict`, and `handoff_layout: scoped` (removing the hardcoded `"schema_version: 2\n"` string replacement in `init_project.py:704`).
- **R-2.2**: WHEN `load_active_schema()` parses `SCHEMA.md`, THE schema engine SHALL validate and expose `schema_version: int`, `index_layout: Literal["flat", "hierarchical"]` (defaulting to `"flat"` when `schema_version <= 2`, `"hierarchical"` when `schema_version >= 3`), `index_max_lines: int | None`, `unknown_key_policy: Literal["strict", "warn"]` (default `"strict"`), `handoff_layout: Literal["flat", "scoped"]` (defaulting to `"flat"` when `schema_version <= 2`, `"scoped"` when `schema_version >= 3`), and optional `merge_queue: dict[str, Any]` (reserved opt-in slot for Phase 23, preserved verbatim). Missing or frontmatter-less `SCHEMA.md` files SHALL continue falling back to legacy `schema_version: 1` defaults, and invalid `enforcement` values SHALL retain existing warning fallback per `test_phase12_enforcement_tiers.py`.
- **R-2.3**: IF `SCHEMA.md` frontmatter declares a non-integer, boolean, or `< 1` `schema_version`, an invalid enum for `index_layout`, `unknown_key_policy`, or `handoff_layout`, a non-integer/boolean/out-of-`[50, 500]` `index_max_lines`, or a non-mapping `merge_queue`, THEN `load_active_schema()` SHALL raise a dedicated `SchemaConfigError(ValidationError)` that callers (`validation.py`, `orient.py`, `doctor.py`, `dispatch.py`, `drift.py`, `handoff.py`, `ci_check.py`) MUST NOT silently swallow, exiting with code `1` consistently across CLI commands.
- **R-2.4**: WHILE `schema_version > CURRENT_SCHEMA_VERSION` (a repository created/upgraded by a newer `brain79` release is accessed by an older binary):
  1. **Read-only commands** (`orient`, `context`, `search`, `read`, `read-batch`, `stats`, `lint`, `ci-check`, `doctor`, `index`, `list`, `schema`, `handoff-read`) SHALL NOT crash and SHALL exit `0` (unless `lint`/`ci-check` finds genuine errors); `orient` SHALL emit an explicit forward-skew banner independently of `AGENTS.md` version checks (`orient.py:53-79` must not early-return before checking `SCHEMA.md`); `doctor` SHALL report `status="info"` (preserving Exit `0`); JSON-emitting commands (`stats --format json`, `lint --format json`, `ci-check --format json`) SHALL surface the forward-skew notice via a structured field or `stderr` without corrupting JSON `stdout`; and non-`x_*` `frontmatter_unknown_key` findings SHALL downgrade automatically to `severity="info"`.
  2. **All mutating commands** SHALL invoke a centralized guard `assert_schema_writable(wiki_root)` covering all 12 mutating entry points (`session-commit`, `edit`, `write`, `write-many`, `handoff-write`, `handoff-purge --apply`, `ingest`, `navigate --regenerate`, `migrate --apply`, `update-project`, `doctor --fix`, `init --upgrade`) and fail closed with exit `1` and an actionable upgrade error so older binaries never clobber newer on-disk formats.
- **R-2.5**: THE frontmatter engine (`validate_frontmatter()`, `autofill_deterministic_fields()`, `dump_frontmatter()`) SHALL:
  1. Unconditionally permit any key matching `^x_[a-z0-9_]+$` on every document type (including `navigation` and `handoff`) with zero errors or warnings, and preserve `x_*` keys verbatim across writes and migrations.
  2. Support lossless YAML round-trip serialization of nested mappings and lists in `dump_frontmatter()` (using `yaml.safe_dump(..., sort_keys=False, allow_unicode=True)` for non-scalar values rather than quoting Python `repr` strings) so `merge_queue`, `custom_types`, and nested `x_*` extensions round-trip cleanly.
  3. Permit optional keys `index_kind`, `section`, and `shard` on `type: navigation`, and optional keys `agent_id`, `worktree_id`, and `session_id` on `type: handoff`.
  4. Provide an explicit advisory return/collector seam on `validate_frontmatter(..., advisories: list[dict[str, Any]] | None = None)` so `unknown_key_policy: warn` (or `schema_version > CURRENT_SCHEMA_VERSION`) allows writes cleanly while letting `check_frontmatter_consistency()` emit `severity="info"` `frontmatter_unknown_key` advisories in `lint`.

### Capability 3 — Multi-agent and multi-worktree `handoffs/` layout

- **R-3.1**: WHERE `handoff_layout: scoped` is active (default for `schema_version >= 3`), WHEN `write_handoff()` creates a handoff, THE handoff engine SHALL write to `.brain-79/handoffs/<scope_slug>/handoff-<YYYY-MM-DD-HHMMSS-mmm>-<rand4>.md` with `schema_version: 2`:
  1. **Plumbing**: `validate_handoff_params()`, `write_handoff()`, `commit_session(handoff={...})`, `_resolve_handoff_path()`, `read_handoff()`, and `orient()` SHALL accept optional `agent_id: str | None = None`, `worktree_id: str | None = None`, and `session_id: str | None = None` (with CLI `--agent-id` on `handoff-write`, `handoff-read`, and `orient`, plus optional `BRAIN79_AGENT_ID` env fallback when CLI/kwarg is omitted).
  2. **Scope sanitization**: `<scope_slug>` is sanitized strictly to lowercase ASCII `[a-z0-9_-]{1,64}` (replacing `/` and disallowed runs with `-`, stripping leading/trailing `-` and `.`, rejecting empty/`..` with fallback `"default"`), derived from `agent_id` if provided, else current `git_branch`, else `"default"`.
  3. **Collision prevention and worktree ID**: `<rand4>` is 4 lowercase hexadecimal characters (`secrets.token_hex(2)`). When inside a linked Git worktree (`.git` is a file pointing via `gitdir:`, matching `handoff_freshness.py:53`), `worktree_id` defaults automatically to `f"wt-{sha256(resolved_project_root_posix)[:12]}"` if not explicitly provided.
- **R-3.2**: WHILE `handoff_layout: flat` is active (`schema_version <= 2`), `write_handoff()` SHALL continue writing flat `.brain-79/handoffs/handoff-<YYYY-MM-DD-HHMMSS-mmm>.md` (`schema_version: 1`) for backward compatibility.
- **R-3.3**: WHEN `_resolve_handoff_path()`, `read_handoff()`, or `_has_recent_wiki_writes()` searches `.brain-79/handoffs/`, THE handoff engine SHALL recursively discover (`rglob("*.md")`) both nested scoped handoffs (`handoffs/<scope>/*.md`) and legacy flat handoffs (`handoffs/*.md`), sorting candidates by parsed recency (`created_at` frontmatter → timestamp in filename → mtime, NEVER lexicographical path order):
  1. For `"latest"` / `""` / `"none"`, prefer the newest handoff matching caller's `agent_id` (when provided), else matching `worktree_id` (when inside a linked worktree), else matching `git_branch`, else overall newest.
  2. For explicit refs (`<scope>/<file>.md`, `<file>.md`, or stem prefix), resolve recursively across both root `handoffs/` and `handoffs/<scope>/` (preserving legacy flat refs such as `2026-01-15-090000-bugfix.md`).
- **R-3.4**: WHEN `compute_handoff_freshness(handoff_path, wiki_root=None)` runs without an explicit `wiki_root`, THE freshness engine SHALL resolve `wiki_root` by walking ancestor directories of `handoff_path` until locating the `"handoffs"` directory and taking its parent (`ancestor.parent`, with `.brain-79` fallback), supporting both nested scopes and custom-named wiki roots. Both `compute_wiki_digest()`, `changed_wiki_articles` (`handoff_freshness.py:391,400,413,425`), and `_has_recent_wiki_writes()` (`handoff.py:135,148`) SHALL exclude all `is_index_path()` files and use recency-sorted handoff discovery.
- **R-3.5**: WHEN `purge_handoffs()` or `doctor` (`handoff_hygiene`) runs, THE engine SHALL traverse `.brain-79/handoffs/` recursively (`rglob("*")`), deleting every file except `.brain-79/handoffs/.gitkeep` on `purge_handoffs(apply=True)` (preserving `test_handoff.py:381-425` behavior for stray files), unregistering full `rel.as_posix()` paths, removing empty scope subdirectories, deleting `.brain-79/.locks/handoffs__*.lock`, and selecting `doctor`'s latest handoff via the shared recency comparator.

### Capability 4 — Format stability ADR, lossless idempotent migration, and compatibility test suite

- **R-4.1**: THE repository SHALL publish `.brain-79/decisions/adr-024-on-disk-format-stability-and-hierarchical-index.md` (`status: accepted`) codifying:
  1. Every frozen committed artifact under `.brain-79/` (`INDEX.md`, `<section>/INDEX.md`, `<section>/INDEX-<hex>.md`, `SCHEMA.md` v3, `drift.lock` v2.0 single-file, `handoffs/` v2 scoped layout, `.gitattributes`, `.gitignore`).
  2. The compatibility policy: dual-read support for at least two minor releases (`schema_version: 2` flat wikis and flat handoffs remain fully operational), forward-compatibility via `x_*` extension keys and read-only graceful degradation on newer `schema_version`, and upgrades strictly via lossless idempotent `brain79 migrate --apply` (with dry-run default).
  3. Explicit record that `drift.lock` sharding was rejected based on Phase 18 empirical refutation of `H-6`.
- **R-4.2**: WHEN `brain79 migrate` (dry-run) runs on a `schema_version: 2` wiki, THE migration engine SHALL report all planned `SCHEMA.md`, `.gitattributes`, `.gitignore`, and hierarchical index transitions while making **zero** disk mutations; WHEN `brain79 migrate --apply` runs:
  1. It SHALL delegate `SCHEMA.md` upgrade to `sync_schema_file(..., dry_run=dry_run)` which is strictly no-op (preserving existing `last_updated`) when `SCHEMA.md` is already at `schema_version: 3` with matching required keys and body, and preserves custom `profile`, `enforcement`, `backlink_label`, `custom_types`, `index_max_lines`, `merge_queue`, and `## Project-specific schema extensions` losslessly via `dump_frontmatter()`.
  2. It SHALL call `clear_schema_cache()` immediately after updating `SCHEMA.md` so subsequent index regeneration reads `schema_version: 3` (`index_layout: hierarchical`).
  3. It SHALL update `.brain-79/.gitattributes` (exact depth-bounded rules from `R-1.6(5)`) and `.brain-79/.gitignore` (`!drift.lock` after `*.lock`).
  4. It SHALL regenerate the hierarchical index tree (`INDEX.md` + `<section>/INDEX.md` + any `<section>/INDEX-<hex>.md`) whenever layout transitioned or any index file is missing/out-of-sync, even when zero leaf article `.md` files changed.
  5. It SHALL preserve all existing leaf articles (including `x_*` keys and backlinks), `drift.lock` digests (zero drift masking), and existing flat handoffs intact.
  6. Running `brain79 migrate --apply` a second time immediately afterward (including across different wall-clock dates) SHALL report zero changes and leave all tracked files byte-identical (strict idempotence).
- **R-4.3**: `brain79 doctor` and `orient()` SHALL check `SCHEMA.md` `schema_version` against `CURRENT_SCHEMA_VERSION` (`3`), reporting an actionable upgrade warning for `< 3` and `status="info"` forward-skew advisory for `> 3`, and `doctor --fix` / `update-project` SHALL upgrade `SCHEMA.md` and `.gitattributes` cleanly (failing closed via `assert_schema_writable()` if `schema_version > 3`).
- **R-4.4**: THE test suite SHALL include:
  1. `tests/test_format_stability_contract.py` pinning golden contract assertions for every frozen committed artifact (`schema_version: 2` flat dual-read, `schema_version: 3` hierarchical + hex-sharded, nested `x_*` + `merge_queue` YAML round-trip, `schema_version: 99` forward-compat read/fail-closed write across all 12 mutators, scoped + legacy flat handoff discovery/freshness/purge, 3-way merge driver across all index variants + empty `%O` + count delta + sharded conflict, `drift.lock` v2.0 stability, and lossless cross-day idempotent `migrate --apply`).
  2. Explicit existing-test alignment: update existing `brain79 init` assertions (`test_project_upgrade_and_doctor.py`, `test_phase12_enforcement_tiers.py`, `test_handoff.py`, `test_cli.py`, `test_session_triage_and_handoff_ergonomics.py`, `test_session_commit.py` Pass 3 rollback) to `schema_version: 3` / scoped handoff defaults while pinning explicit `schema_version: 2` fixtures for dual-read regression coverage.

### Capability 5 — Phase 18 scale benchmark alignment and PyPI gate exit verification

- **R-5.1**: THE Phase 18 harness and its unit tests SHALL be updated strictly for hierarchical/scoped contract parity:
  1. `benchmarks/scale/generator.py`: `compute_tracked_sha256_manifest()` SHALL normalize `last_updated:` on all `is_index_path()` files, normalize `-<rand4>` suffixes in scoped handoff filenames (`handoffs/<scope>/handoff-<ts>-<rand4>.md` preserving `<scope>`), and `simulated_wall_date` stamping SHALL cover root `INDEX.md` and all `<section>/INDEX*.md` files.
  2. `tests/test_scale_generator.py:111`: switch handoff counting from flat `glob("*.md")` to recursive `rglob("*.md")`.
  3. `benchmarks/scale/concurrency.py`: `_classify_conflict_path()` SHALL classify every `is_index_path()` conflict under `"INDEX.md"`, and `action == "delete"` (`concurrency.py:253`) SHALL skip all `is_index_path()` files (not only `INDEX.md`).
  4. `benchmarks/scale/footprint.py`: remain compatible with additive `stats["wiki"]` hierarchical metadata (`index_layout`, `section_index_count`, `max_index_file_lines`).
- **R-5.2**: WHEN Phase 18 harness runs on the release candidate across tiers `S`, `M`, and `L` (`--mode measure --tiers S,M,L` and `--mode concurrency --tiers M`), THE system SHALL pass every format-requiring budget (`S:index_share <= 0.25`, `M:index_share <= 0.25`, `L:index_share <= 0.25`, `L:orient_tokens <= 16_000`, `L:lint_clean == True`, `L:zero_inlining_cliff == False`, `M:unresolved_index_or_lock_conflicts == 0`) and flip hypothesis `H-1` to `REFUTED`.

## Interface and error contract

No new MCP tools (`MCP_TOOLS == 9`) and no new CLI subcommands (`WHITELIST == 27`). Additive CLI flags: optional `--agent-id <str>` on `brain79 handoff-write`, `brain79 handoff-read`, and `brain79 orient`.

| Interface / input | Failure or edge condition | Expected behavior (`fail-closed` / fallback) | Exit code / exception |
|---|---|---|---|
| `SCHEMA.md` frontmatter (`load_active_schema`) | Invalid `schema_version` (`< 1`, bool, non-int), invalid `index_layout`/`unknown_key_policy`/`handoff_layout`, invalid `index_max_lines`, or non-dict `merge_queue` | Raise `SchemaConfigError` (never swallowed by callers); emit actionable field error; zero disk writes | `SchemaConfigError` / Exit `1` |
| Read-only CLI / MCP (`orient`, `context`, `lint`, `ci-check`, `stats`, `read`, `read-batch`, `search`, `doctor`, `index`, `list`, `schema`, `handoff-read`) | Repo has `schema_version > CURRENT_SCHEMA_VERSION` | Succeed with explicit forward-skew advisory (`status="info"` in `doctor`, stderr/structured field on JSON stdout); downgrade non-`x_*` unknown keys to `info` | Exit `0` |
| All 12 mutating CLI / MCP commands (`assert_schema_writable`) | Repo has `schema_version > CURRENT_SCHEMA_VERSION` | Refuse write to avoid corrupting newer format; prompt `brain79` upgrade | Exit `1` |
| `validate_frontmatter()` | Key matches `^x_[a-z0-9_]+$` (scalar, list, or nested dict) | Accept silently and preserve losslessly across writes/migrations | Exit `0` |
| `validate_frontmatter()` | Non-`x_*` unknown key under `unknown_key_policy: strict` (`schema_version <= 3`) | Reject with `rule="frontmatter_unknown_key"` | `ValidationError` / Exit `1` |
| `validate_frontmatter()` | Non-`x_*` unknown key under `unknown_key_policy: warn` | Allow write; collect advisory for `lint` (`severity="info"`) | Exit `0` |
| `brain79 navigate --merge-driver %O %A %B` | Empty `%O` (concurrent `add/add`) | Perform deterministic union merge with additive count reconciliation | Exit `0` |
| `brain79 navigate --merge-driver %O %A %B` | Unsharded `section` vs `section_hub` mismatch or conflicting preamble | Emit conflict markers; fail closed without data loss | Exit `1` |
| `session_commit` Pass 3 / `write_many_articles` | `OSError`/`TimeoutError`/`filelock.Timeout` during index regeneration | Atomically restore all snapshotted `INDEX*.md`, `drift.lock`, registry, articles, and unlink newly created index files | `OSError` / `TimeoutError` / Exit `3` |
| `write_handoff()` | Traversal/invalid chars in `agent_id` or `git_branch` (`../../etc`) | Sanitize strictly to `[a-z0-9_-]{1,64}` (fallback `"default"`); never escape `.brain-79/handoffs/` | Exit `0` (safe path) |
| `brain79 migrate --dry-run` | Unmigrated `schema_version: 2` wiki | Report exact planned `SCHEMA.md`, `.gitattributes`, `.gitignore`, and hierarchical index updates; zero disk mutations | Exit `0` |

## Migration and rollout

- **Default behavior**:
  - New repositories (`brain79 init`) initialize directly at `schema_version: 3` (`index_layout: hierarchical`, `unknown_key_policy: strict`, `handoff_layout: scoped`).
  - Existing repositories at `schema_version: 2` remain untouched and 100% operational in flat dual-read/dual-write mode until the user runs `brain79 update-project` or `brain79 migrate --apply`.
- **Existing test-suite migration policy**:
  - Suites verifying default `brain79 init` outputs (`test_project_upgrade_and_doctor.py`, `test_phase12_enforcement_tiers.py`, `test_handoff.py`, `test_cli.py`, `test_session_triage_and_handoff_ergonomics.py`, `test_session_commit.py`) are updated to expect `schema_version: 3` defaults, while dedicated `schema_version: 2` fixtures in `tests/test_format_stability_contract.py` lock dual-read regression coverage.
- **Upgrade path**:
  1. Preview changes safely with `brain79 migrate` (dry-run default).
  2. Apply losslessly and idempotently with `brain79 migrate --apply` (or `brain79 update-project`).
  3. Verify with `brain79 lint --strict` and `brain79 doctor`.
- **Rollback safety**:
  - `v0.20.0` guarantees full dual-read of `v0.18`/`v0.19` (`schema_version: 2`) repositories and forward-compatible read-only degradation for future `schema_version > 3` repositories; downgrading a migrated `schema_version: 3` repo back to `v0.19.0` requires reverting the migration commit.

## Acceptance criteria (Given / When / Then)

### AC-1 — Canonical index classifier and zero cross-module leakage
- **Verifies**: `R-1.1`, `R-1.4`
- **Method**: `test`
- **Test ref**: `tests/test_phase19_hierarchical_index.py::test_is_index_path_and_16_subsystem_exclusion`
- **Given**: a hierarchical `schema_version: 3` wiki containing `INDEX.md`, `features/INDEX.md`, `features/INDEX-a.md`, `features/auth.md`, and an umbrella article with `applies_to: [".brain-79/features/*.md"]`.
- **When**: `is_index_path()` (including Windows `\`, leading `.brain-79/`, `..`, uppercase hex, `_raw/INDEX.md`, `handoffs/INDEX.md`), `check_article_drift()`, `rank_context_articles()`, `compute_wiki_digest()`, `changed_wiki_articles`, `collect_wiki_stats()`, `list_articles()`, `search_articles()`, `orient()`, `lint_organizational()`, and `run_ci_check()` execute.
- **Then**: only valid depth-0/depth-1 index paths match `is_index_path()`, and all generated index files are excluded from umbrella `applies_to` drift, all 12 article-only lint checks, TF-IDF ranking, `unread_active`, `list_articles`/`search_articles`, `wiki_digest`, governed article counts, and non-ephemeral PR diffs, while `features/auth.md` is tracked normally.

### AC-2 — Hierarchical root, section indexes, and deterministic hex sharding
- **Verifies**: `R-1.2`, `R-1.4`
- **Method**: `test`
- **Test ref**: `tests/test_phase19_hierarchical_index.py::test_hierarchical_generation_sharding_pruning_and_lint`
- **Given**: a `schema_version: 3` wiki with 150 articles in `features/` (exceeding `effective_shard_threshold = 120`), 10 articles in `architecture/`, 1 root-level article, and a custom `backlink_label`.
- **When**: `regenerate_index_navigation()` and `brain79 lint --strict` run (with default `DEFAULT_INDEX_MAX_LINES = 150` and no env override).
- **Then**: root `INDEX.md` lists section links with `(<N> articles)` plus `### General` for the root article (`<= 30` lines); `architecture/INDEX.md` (`index_kind: section`) lists all 10 articles alphabetically with active `backlink_label`; `features/INDEX.md` (`index_kind: section_hub`) links only to non-empty `features/INDEX-<hex>.md` (`index_kind: shard`) files; every index file is `<= 150` lines; adding a 151st feature modifies only one shard file; deleting all articles in a section prunes its obsolete index file(s); and `brain79 lint --strict` exits `0` with 0 errors, 0 warnings, and 0 orphans.

### AC-3 — Orphan detection and `index_desync` across hierarchy
- **Verifies**: `R-1.4`
- **Method**: `test`
- **Test ref**: `tests/test_phase19_hierarchical_index.py::test_root_only_bfs_orphan_and_hierarchy_desync`
- **Given**: a hierarchical wiki where (a) a rogue `topics/INDEX.md` exists unlinked from root `INDEX.md`, and (b) a leaf article `features/missing.md` exists on disk but is removed from `features/INDEX.md`.
- **When**: `brain79 lint --strict` runs in each case.
- **Then**: case (a) flags `topics/INDEX.md` (and any article reachable only from it) as orphans because only root `INDEX.md` seeds BFS; case (b) emits `index_desync` error (`exit 1`).

### AC-4 — `SCHEMA.md` `index_max_lines` precedence, shard clamp, and `flat` dual-read
- **Verifies**: `R-1.3`, `R-1.4`
- **Method**: `test`
- **Test ref**: `tests/test_phase19_hierarchical_index.py::test_flat_v2_dual_read_and_shard_threshold_clamp`, `tests/test_phase19_schema_v3_contract.py::test_get_index_max_lines_precedence_and_curate`
- **Given**: (a) a `schema_version: 2` wiki without `index_layout`, and (b) a wiki declaring `index_max_lines: 60` in `SCHEMA.md` both with and without `BRAIN79_INDEX_MAX_LINES=250`.
- **When**: `regenerate_index_navigation()`, `get_index_max_lines()`, and `brain79 lint --strict` run.
- **Then**: case (a) preserves flat `INDEX.md` with zero section indexes created and passes strict lint; case (b) resolves `60` from `SCHEMA.md` (clamping `effective_shard_threshold` to `40`), resolves `250` when `BRAIN79_INDEX_MAX_LINES=250` overrides it, and `curate.py` reflects the resolved limit.

### AC-5 — Atomic rollback of hierarchical indexes in `session_commit` and `write_many_articles`
- **Verifies**: `R-1.5`
- **Method**: `test`
- **Test ref**: `tests/test_phase19_hierarchical_index.py::test_hierarchical_index_rollback_session_commit_and_write_many`
- **Given**: a hierarchical `schema_version: 3` wiki where `regenerate_index_navigation()` raises an injected `OSError` / `filelock.Timeout` midway after writing a new `topics/INDEX.md` and modifying `INDEX.md`.
- **When**: `commit_session()` and `write_many_articles()` execute.
- **Then**: both fail cleanly (CLI exit `3`), root `INDEX.md`, `.navigation_registry.json`, and `drift.lock` are restored atomically byte-for-byte, and the newly created `topics/INDEX.md` is removed.

### AC-6 — 3-way merge driver across flat, root, section, shard, empty-base, and mismatch
- **Verifies**: `R-1.6`
- **Method**: `test`
- **Test ref**: `tests/test_phase19_hierarchical_index.py::test_merge_driver_all_variants_empty_base_delta_and_mismatch`, `tests/test_phase19_hierarchical_index.py::test_gitattributes_depth_bounded_rules`
- **Given**: concurrent Git branches modifying (a) flat `INDEX.md`, (b) hierarchical root `INDEX.md` (both branches adding 1 feature: `40 -> 41` on each), (c) `features/INDEX.md` (disjoint new features with section-relative links), (d) `features/INDEX-a.md` (empty `%O` concurrent shard creation), and (e) unsharded `section` vs sharded `section_hub` mismatch, in a repo configured with exact depth-bounded `.brain-79/.gitattributes`.
- **When**: `git merge` invokes `brain79 navigate --merge-driver %O %A %B`.
- **Then**: (a), (c), and (d) merge cleanly with exit `0`; (b) reconciles the feature count additively to `42` with exit `0`; (e) fails closed with exit `1` and conflict markers; and `.gitattributes` preserves literal `INDEX.md merge=brain79-index` alongside `*/INDEX.md`, `*/INDEX-[0-9a-f].md`, `_raw/** !merge`, and `handoffs/** !merge`.

### AC-7 — Bounded `orient()` inlining and `stats` hierarchical telemetry
- **Verifies**: `R-1.7`
- **Method**: `test`
- **Test ref**: `tests/test_phase19_hierarchical_index.py::test_orient_root_only_inlining_and_stats_telemetry`
- **Given**: a hierarchical `schema_version: 3` wiki with 150+ articles across 6 sections.
- **When**: `brain79 orient --task "..."` and `brain79 stats --format json` execute.
- **Then**: `orient()` inlines root `INDEX.md` (not section/shard index bodies), keeps `index_share < 0.25`, inlines ranked governing articles without hitting the zero-inlining cliff, `stats["wiki"]` reports `index_layout == "hierarchical"`, `section_index_count >= 6`, and `max_index_file_lines <= 150`, and `stats["context_budget"]["full_wiki_chars"] == total_chars + index_chars`.

### AC-8 — `schema_version` validation, `x_*` + nested YAML round-trip, and forward-compat guard
- **Verifies**: `R-2.1`, `R-2.2`, `R-2.3`, `R-2.4`, `R-2.5`
- **Method**: `test`
- **Test ref**: `tests/test_phase19_schema_v3_contract.py::test_schema_config_validation_raises_and_propagates`, `tests/test_phase19_schema_v3_contract.py::test_x_ext_and_nested_yaml_roundtrip`, `tests/test_phase19_schema_v3_contract.py::test_unknown_key_policy_warn_and_advisories`, `tests/test_phase19_schema_v3_contract.py::test_forward_compat_readonly_and_12_mutators_fail_closed`
- **Given**: (a) an article with scalar and nested-dict `x_*` keys (`x_meta: {owner: payments, tier: 1}`) and a `SCHEMA.md` with `merge_queue: {mode: squash, max_retries: 2}`, (b) wikis with invalid `index_layout: invalid`, `index_max_lines: 999`, or non-dict `merge_queue`, (c) a wiki with `unknown_key_policy: warn` and a non-`x_*` unknown key, and (d) a wiki with `schema_version: 99`, an older/missing `AGENTS.md`, and a non-`x_*` unknown key.
- **When**: `validate_frontmatter()`, `dump_frontmatter()`, `brain79 lint --strict --format json`, `brain79 orient`, `brain79 stats --format json`, `brain79 doctor`, and all 12 mutating commands execute.
- **Then**: (a) passes strict write, lint, and `sync_schema_file` with nested dicts round-tripped losslessly; (b) raises `SchemaConfigError` (exit `1`) across callers without silent fallback; (c) allows writes and emits `severity="info"` in `lint`; (d) succeeds with exit `0` on all read-only commands (emitting forward-skew notice in `orient` despite missing `AGENTS.md`, `status="info"` in `doctor`, valid JSON stdout on `--format json`, and `info`-downgraded unknown key), while all 12 mutating commands fail closed with exit `1`.

### AC-9 — Scoped multi-agent/worktree `handoffs/` layout, freshness, and purge
- **Verifies**: `R-3.1`, `R-3.2`, `R-3.3`, `R-3.4`, `R-3.5`
- **Method**: `test`
- **Test ref**: `tests/test_format_stability_contract.py::test_scoped_handoff_write_and_traversal_sanitization`, `tests/test_format_stability_contract.py::test_scoped_handoff_worktree_id_and_recency_discovery`, `tests/test_format_stability_contract.py::test_handoff_freshness_ancestor_walk_and_index_exclusion`, `tests/test_format_stability_contract.py::test_purge_handoffs_and_doctor_hygiene_recursive`
- **Given**: a custom-named `schema_version: 3` wiki (`tmp_path / "custom_wiki"`) containing a legacy flat handoff (`handoffs/2026-01-10-120000-legacy.md`), a stray file in a scope dir, and two agents (`agent_a`, `agent/../../escape`) writing concurrent handoffs via CLI `--agent-id` / `commit_session(handoff=...)` including inside a linked Git worktree.
- **When**: `write_handoff()`, `_resolve_handoff_path()`, `compute_handoff_freshness(..., wiki_root=None)`, `_has_recent_wiki_writes()`, `doctor`, and `purge_handoffs(apply=True)` execute.
- **Then**: new handoffs land under sanitized `handoffs/<scope_slug>/handoff-<ts>-<rand4>.md` (`schema_version: 2`, `worktree_id: wt-<12-hex>` in linked worktrees) with zero path traversal and zero collisions; `compute_handoff_freshness(..., wiki_root=None)` resolves `custom_wiki` via `"handoffs"` ancestor walk and ignores section index regeneration in `wiki_digest`, `changed_wiki_articles`, and `_has_recent_wiki_writes()`; `_resolve_handoff_path()` resolves both nested and legacy flat refs by recency preferring `agent_id` → `worktree_id` → `git_branch`; `doctor` selects newest handoff by recency; and `purge_handoffs(apply=True)` removes all nested files (including stray files) and empty scope dirs while preserving `.gitkeep`.

### AC-10 — Lossless cross-day idempotent `migrate --apply`, `ADR-024`, and golden compatibility suite
- **Verifies**: `R-4.1`, `R-4.2`, `R-4.3`, `R-4.4`
- **Method**: `test`
- **Test ref**: `tests/test_format_stability_contract.py::test_migrate_dry_run_and_lossless_cross_day_idempotent_apply`, `tests/test_format_stability_contract.py::test_v2_dual_read_and_v3_hierarchical_golden_contract`, `tests/test_format_stability_contract.py::test_adr_024_published_and_valid`
- **Given**: a realistic `schema_version: 2` flat repository with active articles (including nested `x_*` keys), valid `drift.lock` v2.0, custom `SCHEMA.md` extensions, and flat historical handoffs.
- **When**: `brain79 migrate` (dry-run), `brain79 migrate --apply` (pass 1), `brain79 migrate --apply` (pass 2 on a simulated next calendar day), `brain79 lint --strict`, `brain79 doctor`, and `tests/test_format_stability_contract.py` execute.
- **Then**: dry-run reports schema/`.gitattributes`/`.gitignore`/index transitions with zero disk mutations; pass 1 upgrades `SCHEMA.md` to v3, clears schema cache, updates `.gitattributes`, generates hierarchical indexes even with zero article edits, preserves `drift.lock` digests and flat handoffs with zero drift masking, and passes `lint --strict` + `doctor`; pass 2 reports 0 changes and preserves `SCHEMA.md` `last_updated` byte-identically; `ADR-024` exists with `status: accepted`; and all golden compatibility + aligned legacy suites pass.

### AC-11 — Phase 18 scale benchmark alignment and format-wall clearance (`S`–`L`)
- **Verifies**: `R-5.1`, `R-5.2`
- **Method**: `demo`
- **Test ref**: `tests/test_scale_generator.py`, `tests/test_scale_concurrency.py`, `tests/test_scale_metrics.py`, `scripts/run_scale_benchmark.py` (`--mode measure --tiers S,M,L` & `--mode concurrency --tiers M`)
- **Given**: the updated Phase 18 benchmark harness (`benchmarks/scale/`) and a `v0.20.0` release candidate implementing `SPEC-019`.
- **When**: `uv run pytest tests/test_scale_*.py` runs, followed by `scripts/run_scale_benchmark.py --mode measure --tiers S,M,L --repeat 3 --skip-soak` and `--mode concurrency --tiers M`.
- **Then**: all scale unit tests pass (including cross-day determinism with multi-index `simulated_wall_date` + `-<rand4>` handoff normalization, `rglob` handoff count, and section-index conflict classification under `"INDEX.md"`); `S:index_share <= 0.25`, `M:index_share <= 0.25`, `L:index_share <= 0.25`, `L:orient_tokens <= 16_000`, `L:lint_clean == True`, `L:zero_inlining_cliff == False`, and `M:unresolved_index_or_lock_conflicts == 0` all pass; and `H-1` flips from `CONFIRMED` to `REFUTED`.

## Wiki impact map

| New or modified code paths | Target `.brain-79/` article | Action (`create` / `update` / `verify`) |
|---|---|---|
| Format stability policy & hierarchical index architecture | `decisions/adr-024-on-disk-format-stability-and-hierarchical-index.md` | `create` |
| `src/brain79/core/navigation.py`, `validation.py`, `frontmatter.py`, `lint.py`, `lint_organizational.py`, `orient.py`, `curate.py`, `context.py`, `wiki.py` | `features/organizational-enforcement.md` | `update` |
| `src/brain79/core/handoff.py`, `handoff_freshness.py` | `decisions/adr-025-session-transition-feature-removal.md` | `update` |
| `src/brain79/core/navigation.py` (merge driver), `init_project.py` (`.gitattributes`) | `features/team-collaboration-and-onboarding.md` | `update` |
| `src/brain79/core/migration.py`, `doctor.py`, `init_project.py` | `features/project-upgrade-and-multi-harness-doctor.md` | `update` |
| `src/brain79/core/drift.py`, `session_commit.py` | `features/transitive-drift-and-ripple-guards.md` | `update` |
| `src/brain79/core/ci_check.py` | `features/lifecycle-hooks-and-ci-gate.md` | `update` |
| `src/brain79/core/stats.py` | `features/polyglot-ast-guards-and-stats.md` | `update` |
| `src/brain79/cli/dispatch.py` | `features/cli.md` | `update` |
| `src/brain79/cli/dispatch.py` (exit codes & writable guard) | `architecture/dispatcher.md` | `update` |
| `benchmarks/scale/generator.py`, `concurrency.py`, `footprint.py` | `architecture/benchmark-harnesses.md` | `update` |
| Roadmap status & Phase 20 PyPI gate update | `architecture/roadmap-industrial-scale.md` | `update` |
| System state & schema v3 invariants | `architecture/current-state.md` | `update` |
| Release notes (`v0.20.0`) | `changelog/v0-20-0.md` | `create` |

## Verification gate

All commands must pass with exit code `0` before transitioning status to `implemented`:

```bash
uv run pytest
uv run mypy src tests benchmarks scripts/run_scale_benchmark.py
uv run brain79 lint --strict
uv run brain79 ci-check --enforcement strict
uv run brain79 doctor  # Fresh CI checkouts allowlist local-only git_merge_driver warnings (see tests/test_ci_workflow.py)
uv run python scripts/run_scale_benchmark.py --mode measure --tiers S,M,L --repeat 3 --skip-soak --out "$(mktemp -d)"
uv run python scripts/run_scale_benchmark.py --mode concurrency --tiers M --out "$(mktemp -d)"
```

## Amendments

| Date | Author | Change summary | Impacted IDs |
|---|---|---|---|
| — | — | No amendments recorded yet. | — |

## Wiki distillation checklist (post-implementation)

- [x] Execute every row in `## Wiki impact map` (ADR-018 compliant, `<= 20 KB`, non-overlapping `applies_to`).
- [x] Populate `Test ref` on every `AC-*` entry and ensure all amendments are recorded in `## Amendments`.
- [x] Record `ADR-024` in `.brain-79/decisions/adr-024-on-disk-format-stability-and-hierarchical-index.md` (`status: accepted`).
- [x] Run `brain79 migrate --apply` on this repository's own `.brain-79/` so `SCHEMA.md` upgrades to `schema_version: 3` and `brain79 doctor` exits `0`.
- [x] Add release notes in `CHANGELOG.md` and `.brain-79/changelog/v0-20-0.md`.
- [x] Update `.brain-79/architecture/roadmap-industrial-scale.md` status and archive link.
- [x] Set frontmatter `status: implemented` and move this file to `specs/archive/`.
