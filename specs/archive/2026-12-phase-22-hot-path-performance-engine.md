---
spec_schema: 1
spec_id: SPEC-202612-phase-22-hot-path-performance-engine
title: Phase 22 hot-path performance engine
kind: feature
status: implemented
owner: xilax79
last_updated: 2026-12-17
target_version: 0.22.0
depends_on: []
superseded_by:
context_refs:
  - .brain-79/architecture/roadmap-industrial-scale.md
  - .brain-79/topics/phase-18-scale-benchmark-results.md
  - .brain-79/decisions/adr-024-on-disk-format-stability-and-hierarchical-index.md
  - .brain-79/decisions/adr-017-semantic-version-calibration-for-pre-ga-maturation.md
  - .brain-79/features/lifecycle-hooks-and-ci-gate.md
  - .brain-79/features/polyglot-ast-guards-and-stats.md
  - .brain-79/features/version-governance.md
  - .brain-79/architecture/benchmark-harnesses.md
  - benchmarks/scale/evaluator.py
  - benchmarks/scale/tiers.py
  - .github/workflows/ci.yml
verification_commands:
  - uv run pytest -q tests/test_phase22_prefix_index.py tests/test_phase22_diff_scope.py tests/test_phase22_lint_snapshot.py tests/test_phase22_oid_cache.py tests/test_phase22_timeout_contract.py tests/test_phase22_fts5_index.py tests/test_phase22_perf_budgets.py
  - uv run pytest -q tests/test_specs_governance.py
  - uv run pytest -q tests/test_drift.py tests/test_phase14_ci_check_and_hooks.py tests/test_lint_organizational.py tests/test_handoff_freshness.py tests/test_context.py tests/test_phase15_stats.py
  - uv run mypy src tests
  - bash smoke.sh
  - uv run brain79 lint --strict
  - uv run brain79 ci-check --enforcement strict
  - uv run brain79 doctor --format json > doctor_report.json || true
  - uv run python -m tests.test_ci_workflow --validate-doctor doctor_report.json
adversarial:
  status: passed
  reviewer: pi/opencode-go/deepseek-v4.1-flash@high
  rounds: 4
frozen_sha256: 4370d410be735f2a4f4b6da329630ae80355b66c4f1c05ca995a21b2fb9a9137
related_wiki:
  - architecture/roadmap-industrial-scale.md
  - topics/phase-18-scale-benchmark-results.md
  - decisions/adr-024-on-disk-format-stability-and-hierarchical-index.md
  - decisions/adr-017-semantic-version-calibration-for-pre-ga-maturation.md
  - features/lifecycle-hooks-and-ci-gate.md
  - features/polyglot-ast-guards-and-stats.md
  - features/version-governance.md
  - architecture/benchmark-harnesses.md
  - features/transitive-drift-and-ripple-guards.md
  - decisions/adr-025-session-transition-feature-removal.md
target_wiki:
  - features/hot-path-performance.md
  - features/lifecycle-hooks-and-ci-gate.md
  - features/polyglot-ast-guards-and-stats.md
  - features/transitive-drift-and-ripple-guards.md
  - decisions/adr-025-session-transition-feature-removal.md
  - architecture/benchmark-harnesses.md
  - architecture/roadmap-industrial-scale.md
  - features/version-governance.md
---

# SPEC-202612-phase-22-hot-path-performance-engine — Phase 22 hot-path performance engine

## Problem statement and goal

Phase 18 measured a multiplicative cost on the hot path: at tier `L` (500 articles, 50k files) `lint_strict` p95 reached `103.81 s`, `ci_check_10` p95 reached `55.24 s` invariant to diff size, and `orient_task` degraded to `58.60 s`, driven by the `O(articles x files)` `applies_to` cross-product in `WorkspaceIndex.find_matching_files()` (`src/brain79/core/drift.py`). The same baseline confirmed a silent `handoff_freshness.py` timeout at 50k files (fresh handoffs degraded to `code_digest: unknown` with exit `0`) and a `distractor-heavy` Recall@4 fall to `0.50` at 500 articles.

Goal: make per-operation cost follow the diff and the query instead of the repository size, by landing a directory-prefix `applies_to` index, diff-scoped `ci-check` with single-pass lint, a derived-state Git-OID content-hash cache, visible timeouts with bounded in-process caches, and a derived-state SQLite FTS5 BM25 index for Signal 2 — while changing zero committed `.brain-79/` formats under ADR-024.

## Non-goals (out of scope)

- **No lockfile sharding**: hypothesis `H-6` was refuted by Phase 18 (0 unresolved conflicts over 200 concurrent merges), so `.brain-79/drift.lock` stays a single Git-tracked file.
- **No committed-format changes**: no new or altered keys in `SCHEMA.md`, no `drift.lock` schema change, no frontmatter, index-layout, or `handoffs/` layout change, and no new tracked file under `.brain-79/`.
- **No embeddings or vector search**: TF-IDF is replaced only by lexical FTS5 BM25 over wiki articles, preserving the zero-vector-DB thesis recorded in the roadmap deferred backlog.
- **No MCP Code Mode**: the 9-tool MCP surface and its in-process call model stay as they are.
- **No PyPI publication**: Trusted Publishers is Phase 20 work under its own future spec; this spec only documents the roadmap re-mapping.
- **No workspace-file full-text search change**: `brain79 search` over workspace files keeps its ripgrep and pure-Python paths; FTS5 covers wiki articles for context ranking only.
- **No new runtime dependency**: caching uses the standard library only, and `pyproject.toml` dependency lists stay untouched.

## Dependencies

- **Prefix-index seam**: `WorkspaceIndex.build()`, `find_matching_files()`, and `match_applies_to_pattern()` in `src/brain79/core/drift.py`, already shared by `orient`, `ci-check`, `lint`, `session_commit`, and `stats`.
- **Diff and ripple seams**: `_resolve_changed_files()`, `_partition_changed_files()`, and `_collect_impact_and_adrs()` in `src/brain79/core/ci_check.py`, plus `detect_all_drift()` and its transitive ripple expansion in `src/brain79/core/drift.py`.
- **Lint seams**: `collect_wiki_lint_results()` in `src/brain79/core/lint.py` and `lint_organizational()` in `src/brain79/core/lint_organizational.py`, which today run 25 organizational checks over separately filtered file lists.
- **Git seams**: `git_ls_files()`, `git_hash_object_stdin_paths()`, `git_dirty_paths()`, and `GitSessionCache` in `src/brain79/core/git_ops.py`, plus `resolve_article_baseline_commit()` consumed by Guard C in `src/brain79/core/ast_guards/orchestrator.py` and `python_inspector.py`.
- **Ranking seam**: `rank_context_articles()` and `get_context()` in `src/brain79/core/context.py` (Signal 1 path binding, Signal 2 field-weighted TF-IDF, Signal 3 ADR expansion).
- **Benchmark harness**: `benchmarks/scale/tiers.py`, `benchmarks/scale/evaluator.py` (ratified Phase 22 budget table), `benchmarks/scale/hotpath.py`, `benchmarks/scale/soak.py`, `benchmarks/scale/retrieval.py`, and `scripts/run_scale_benchmark.py`.
- **External / optional**: none for the core; the optional `brain79[polyglot]` extra is untouched.

## Constraints and invariants

- **Frozen committed contract**: [ADR-024](../.brain-79/decisions/adr-024-on-disk-format-stability-and-hierarchical-index.md) freezes `schema_version: 3` artifacts (hierarchical indexes, `SCHEMA.md`, single-file `drift.lock` v2.0, scoped `handoffs/`); every cache introduced here is derived state under `.brain-79/.cache/`, excluded from brain79 scans in code, and outside those artifacts; the tracked `.brain-79/.gitignore` receives no new entry and stays byte-identical.
- **Drift digest schema**: `drift.lock` keeps its `sha256:<16-hex>` normalized-content values (`^sha256:[0-9a-f]{16}$`), so a cache hit or miss for the same bytes yields the identical stored string.
- **Versioning**: pre-GA minor increments per [ADR-017](../.brain-79/decisions/adr-017-semantic-version-calibration-for-pre-ga-maturation.md); `target_version: 0.22.0` in this file is informational and the roadmap owns release numbering.
- **Read-only zero-mutation**: the Phase 17 invariant exercised by `tests/test_phase17_drift_lock_core.py` (orient, stats, ci-check, lint, read, read-batch, context, list, search create zero files under `.brain-79/`) is preserved verbatim by the cache write rules in this spec.
- **Lifecycle fail-open**: `run_lifecycle_hook()` in `src/brain79/core/ci_check.py` keeps ADR-021 behavior (`{}` on stdout, exit `0`, at most `1800.0 s` / `60.0 s` `/tmp` guard TTLs) and gains no cache writes.
- **CLI and MCP symmetry**: `MCP_TOOLS` stays at 9 entries in `src/brain79/server.py` and the CLI whitelist stays at 27 commands per ADR-020.
- **Concurrency and cross-platform I/O**: cache writes happen only inside `session_commit`, after its wiki writes succeed, using same-directory temp file plus `os.replace` per ADR-014, and never touch tracked files (including `.brain-79/.gitignore`).
- **Exit codes**: dispatcher policy (`0` success, `1` validation or operational failure, `2` invalid argument or `FileNotFoundError`, `3` `PermissionError`/`TimeoutError`/`OSError`, `130` interrupt) per `.brain-79/architecture/dispatcher.md`; timeout surfaces in this spec map onto it in the interface table below.
- **Documentation style**: sentence case headings and `<= 20 KB` living manuals per ADR-015 and ADR-018.

## Context, dependencies and constraints

- **Roadmap scope**: the Phase 22 section of `.brain-79/architecture/roadmap-industrial-scale.md` names five engine targets (prefix index, diff-scoped ci-check plus single-pass lint, Git-OID cache, silent-timeout remediation with bounded MCP caches, FTS5 index) and the exit criterion quoted in Capability 6.
- **Measured baselines**: `.brain-79/topics/phase-18-scale-benchmark-results.md` records tier sizes (`S` 50/1k, `M` 120/10k, `L` 500/50k articles/files), the `55 s`–`104 s` cross-product cliff, `session_commit_verified` peak RSS `262.7 MiB` at `L`, and the refuted `H-6`.
- **Ratified budgets**: `benchmarks/scale/evaluator.py` `_TIER_BUDGETS` already carries Phase 22 thresholds per tier and metric; Capability 6 pins the gated subset as decidable constants instead of referencing that table by pointer alone.
- **Guard C consumer**: `.brain-79/features/polyglot-ast-guards-and-stats.md` documents the two-pass `resolve_article_baseline_commit()` walk (`max_commits = 50`, `GitSessionCache` reuse) whose digest comparisons benefit from the OID cache without changing its pass rules.
- **CI gate consumer**: `.brain-79/features/lifecycle-hooks-and-ci-gate.md` documents `run_ci_check()` ordering (one shared `WorkspaceIndex`, corrupt-lockfile `ValidationError`, dual-tier enforcement) that diff-scoping must not reorder.
- **Version governance consumer**: `.brain-79/features/version-governance.md` ties `src/brain79/__init__.py.__version__`, the README badge, and changelog parity to one release number, which the closure checklist replays for `0.22.0`.

## Assumptions and decisions

- **Decision (owner, 2026-12-16)**: Phase 22 is implemented first, before Phase 20, so PyPI publication stays last; this spec runs ahead of the roadmap ordering table and the roadmap is re-mapped during distillation, not here.
- **Decision (owner, 2026-12-16)**: the proposed `target_version` is `0.22.0`, recorded as informational only; exact renumbering of the later Phase 20 and Phase 23 roadmap entries remains a distillation action (see Q-5).
- **Decision**: `.brain-79/.cache/` hosts both caches (`.brain-79/.cache/content-hashes.json`, `.brain-79/.cache/fts5.sqlite3`) by code-only exclusion under Capability 1; the frozen tracked `.brain-79/.gitignore` gets no entry, so cache files stay untracked derived state that brain79 scans exclude in code and reverting the binary leaves them inert on disk.
- **Assumption**: a clean tracked file's index blob OID (`git ls-files -s`, stage 0) identifies the same normalized bytes that the streaming digest hashes, so `oid -> sha256:<16-hex>` is a sound memo; the dirty-path bypass in Capability 3 is the guard that keeps this assumption checkable.
- **Assumption**: the Phase 18 reference host (`Darwin arm64`, 8 CPUs, `git 2.39.3`, `ripgrep 15.1.0`, seed `42`) remains the budget host until Q-1 is decided; CI timing assertions use `BRAIN79_PERF_FACTOR` scaling instead of absolute seconds.
- **Assumption**: stdlib `sqlite3` in supported CPython builds exposes FTS5 (`porter unicode61` tokenizer); builds without it take the TF-IDF fallback defined in Capability 5, which keeps Q-2 about rebuild surfaces rather than availability.
- **Decision**: `handoff_freshness` code-digest values are byte-identical before and after the incremental sourcing change for an identical tree, so handoffs written by older binaries still compare equal; only the provenance of each per-file token changes.

## Open questions

All open questions MUST be resolved (`[x]`) before the owner transitions this specification from `draft` to `approved`.

- [x] **Q-1 — reference host**: is the Phase 18 host (`Darwin arm64`, 8 CPUs, `git 2.39.3`, `ripgrep 15.1.0`, seed `42`) still the canonical host for the tier `M`/`L` budget gates in Capability 6, or do the gates move to GitHub-hosted runners with `BRAIN79_PERF_FACTOR` (today `3` on Linux/macOS, `5` on Windows in `.github/workflows/ci.yml`) scaling? Decision owner: `xilax79`. **Decision (owner, 2026-12-16): the Phase 18 host (Darwin arm64, 8 CPUs, seed 42) remains canonical for the tier M/L gates; GitHub-hosted runners keep the existing `BRAIN79_PERF_FACTOR` scaling.**
- [x] **Q-2 — FTS5 rebuild surfaces**: `session_commit` is the sole automatic FTS5 writer in Capability 5; should `brain79 update-project` and `brain79 doctor --fix` also rebuild the index (giving the scale benchmark a one-command warm-up), or does the benchmark harness gain its own explicit warm-up step in `scripts/run_scale_benchmark.py`? Decision owner: `xilax79`. **Decision (owner, 2026-12-16): `session_commit` remains the sole automatic FTS5 writer; the benchmark harness performs an explicit warm-up step in S5; `update-project` and `doctor --fix` do not rebuild the index.**
- [x] **Q-3 — dirty-file OID hits**: Capability 3 conservatively bypasses the cache for dirty tracked paths; may a follow-on optimization admit dirty paths whose `git hash-object` output equals the stage-0 OID, and is that optimization inside `0.22.0` scope or deferred? Decision owner: `xilax79`. **Decision (owner, 2026-12-16): the conservative cache bypass for dirty tracked paths stays in `0.22.0`; admitting dirty paths by OID equality is deferred out of scope.**
- [x] **Q-4 — freshness timeout value**: the incremental handoff digest makes one `git ls-files -s -z --cached` call plus at most one `git status --porcelain` call; confirm the per-call timeout for those two calls (`10.0 s` proposed here) against a measured tier `L` run before approval. Decision owner: `xilax79`. **Decision (owner, 2026-12-16): `10.0 s` per call confirmed as specified; the tier L measurement in S5 confirms it empirically.**
- [x] **Q-5 — roadmap renumbering**: when Phase 22 ships as `0.22.0` ahead of Phase 20, which versions do Phase 20 (PyPI) and Phase 23 (team operations) take in `.brain-79/architecture/roadmap-industrial-scale.md`, and does the Phase 20 entry keep `v0.22.0` as a stale cross-reference anywhere else? Decision owner: `xilax79`. **Decision (owner, 2026-12-16): Phase 22 ships as `0.22.0`, Phase 20 (PyPI) becomes `0.23.0`, Phase 23 becomes `0.24.0`; stale cross-references are updated in the roadmap at spec closure (S5).**

## Requirements (EARS)

- Authoring note for reviewers: each bullet carries exactly one outcome; numeric constants are pinned in the requirement text itself.

### Capability 1 — Directory-prefix applies_to index

- **R-1.1**: THE `WorkspaceIndex` in `src/brain79/core/drift.py` SHALL bucket every path in `all_paths` by each ancestor directory prefix (for example `src`, `src/auth`) constructed once in `WorkspaceIndex.build()`.
- **R-A1.1**: THE `WorkspaceIndex` in `src/brain79/core/drift.py` SHALL bucket every path in `all_paths` by each ancestor directory prefix (for example `src`, `src/auth`) constructed once in `WorkspaceIndex.build()`.
- **R-1.2**: WHEN `find_matching_files()` evaluates a pattern whose literal directory prefix before the first wildcard segment is non-empty, THE matcher SHALL normalize that prefix through `wiki_rel` and `known_wiki_prefixes` (for example `features` to `.brain-79/features`) before bucket lookup, invoke `match_applies_to_pattern()` only for candidate paths under the normalized prefix, and fall back to all buckets when no normalized bucket exists.
- **R-A1.2**: WHEN `find_matching_files()` evaluates a pattern whose literal directory prefix before the first wildcard segment is non-empty, THE matcher SHALL normalize that prefix through `wiki_rel` and `known_wiki_prefixes` (for example `features` to `.brain-79/features`) before bucket lookup, invoke `match_applies_to_pattern()` only for candidate paths under the normalized prefix, and fall back to all buckets when no normalized bucket exists.
- **R-1.3**: WHERE a pattern has an empty literal prefix (leading wildcard segment such as `**/*.py` or `*.py`), THE matcher SHALL evaluate candidates from all buckets and return the identical sorted result set as the pre-change full scan.
- **R-A1.3**: WHERE a pattern has an empty literal prefix (leading wildcard segment such as `**/*.py` or `*.py`), THE matcher SHALL evaluate candidates from all buckets and return the identical sorted result set as the pre-change full scan.
- **R-1.4**: IF `overlay_fs` paths are merged during `WorkspaceIndex.build()`, THEN THE bucket construction SHALL include those overlay paths before any matching occurs.
- **R-A1.4**: IF `overlay_fs` paths are merged during `WorkspaceIndex.build()`, THEN THE bucket construction SHALL include those overlay paths before any matching occurs.
- **R-1.5**: THE `.brain-79/.cache/` prefix SHALL be excluded from `all_paths` and from every bucket in both the git-backed and the filesystem-fallback scans.
- **R-A1.5**: THE `.brain-79/.cache/` prefix SHALL be excluded from `all_paths` and from every bucket in both the git-backed and the filesystem-fallback scans.

### Capability 2 — Diff-scoped ci-check and single-pass lint

- **R-2.1**: WHEN `run_ci_check()` in `src/brain79/core/ci_check.py` resolves a non-empty changed-file set, THE drift step SHALL call `detect_all_drift()` exactly once with `only_articles` scoped to the union defined in the interface contract.
- **R-A2.1**: WHEN `run_ci_check()` in `src/brain79/core/ci_check.py` resolves a non-empty changed-file set, THE drift step SHALL call `detect_all_drift()` exactly once with `only_articles` scoped to the union defined in the interface contract.
- **R-2.2**: WHILE `lint_organizational()` in `src/brain79/core/lint_organizational.py` executes, THE lint engine SHALL read and parse each candidate `.md` file at most once per invocation and pass that single parsed snapshot to every organizational check.
- **R-A2.2**: WHILE `lint_organizational()` in `src/brain79/core/lint_organizational.py` executes, THE lint engine SHALL read and parse each candidate `.md` file at most once per invocation and pass that single parsed snapshot to every organizational check.
- **R-2.3**: IF the diff range is empty or unresolvable (no `--base`, no dirty paths, and no `GITHUB_BASE_REF` fallback), THEN THE `ci-check` drift step SHALL evaluate the full corpus exactly as the pre-change implementation does.
- **R-A2.3**: IF the diff range is empty or unresolvable (no `--base`, no dirty paths, and no `GITHUB_BASE_REF` fallback), THEN THE `ci-check` drift step SHALL evaluate the full corpus exactly as the pre-change implementation does.
- **R-2.4**: THE transitive ripple expansion for diff-scoped drift SHALL iterate to a fixpoint over reverse `applies_to` edges among active articles before any digest comparison runs.
- **R-A2.4**: THE transitive ripple expansion for diff-scoped drift SHALL iterate to a fixpoint over reverse `applies_to` edges among active articles before any digest comparison runs.
- **R-2.5**: WHEN the diff touches `.brain-79/` articles directly, THE scoped set SHALL include those changed articles themselves in addition to workspace-intersecting and ripple-reached articles.
- **R-A2.5**: WHEN the diff touches `.brain-79/` articles directly, THE scoped set SHALL include those changed articles themselves in addition to workspace-intersecting and ripple-reached articles.

### Capability 3 — Git-OID content-hash cache

- **R-3.1**: THE git layer in `src/brain79/core/git_ops.py` SHALL expose a stage-0 OID map built from a single `git ls-files -s -z --cached` invocation per operation, excluding stages 1, 2, and 3 conflict entries.
- **R-A3.1**: THE git layer in `src/brain79/core/git_ops.py` SHALL expose a stage-0 OID map built from a single `git ls-files -s -z --cached` invocation per operation, excluding stages 1, 2, and 3 conflict entries.
- **R-3.2**: WHEN a tracked stage-0 path is clean and its OID is present in `.brain-79/.cache/content-hashes.json`, THE digest computation SHALL return the cached `sha256:<16-hex>` value without opening the working file.
- **R-A3.2**: WHEN a tracked stage-0 path is clean and its OID is present in `.brain-79/.cache/content-hashes.json`, THE digest computation SHALL return the cached `sha256:<16-hex>` value without opening the working file.
- **R-3.3**: IF a path is dirty, untracked, conflicted, or absent from the stage-0 map, THEN THE digest computation SHALL bypass the cache and hash the working bytes through the existing streaming path.
- **R-A3.3**: IF a path is dirty, untracked, conflicted, or absent from the stage-0 map, THEN THE digest computation SHALL bypass the cache and hash the working bytes through the existing streaming path.
- **R-3.4**: WHEN a digest is computed for a clean tracked stage-0 path, THE persisting operation SHALL store the `oid -> sha256:<16-hex>` pair in the pinned JSON cache format defined in the interface contract.
- **R-A3.4**: WHEN a digest is computed for a clean tracked stage-0 path, THE persisting operation SHALL store the `oid -> sha256:<16-hex>` pair in the pinned JSON cache format defined in the interface contract.
- **R-3.5**: IF the cache file is unparseable, declares a version other than `1`, or contains a key that is not a 40-hex or 64-hex OID or a value outside `^sha256:[0-9a-f]{16}$`, THEN THE reader SHALL discard the offending entries and recompute without failing the operation.
- **R-A3.5**: IF the cache file is unparseable, declares a version other than `1`, or contains a key that is not a 40-hex or 64-hex OID or a value outside `^sha256:[0-9a-f]{16}$`, THEN THE reader SHALL discard the offending entries and recompute without failing the operation.
- **R-3.6**: WHILE any cache is present, THE `drift.lock` writer SHALL emit exactly the pre-change v2.0 entries with `sha256:<16-hex>` digests and write no cache-derived keys into `drift.lock`.
- **R-A3.6**: WHILE any cache is present, THE `drift.lock` writer SHALL emit exactly the pre-change v2.0 entries with `sha256:<16-hex>` digests and write no cache-derived keys into `drift.lock`.
- **R-3.7**: THE read-only surfaces (`orient`, `stats`, `ci-check` including `--lifecycle-hook`, `lint`, `context`, `search`, `read`, `read-batch`) SHALL NOT create, modify, or delete any file under `.brain-79/.cache/`.
- **R-A3.7**: THE read-only surfaces (`orient`, `stats`, `ci-check` including `--lifecycle-hook`, `lint`, `context`, `search`, `read`, `read-batch`) SHALL NOT create, modify, or delete any file under `.brain-79/.cache/`.

### Capability 4 — Visible timeouts, incremental handoff digest, bounded caches

- **R-4.1**: THE code digest in `src/brain79/core/handoff_freshness.py` SHALL be assembled from the stage-0 OID map plus per-path hashing of dirty or untracked paths only, equal to the pre-change digest value for an identical tree.
- **R-A4.1**: THE code digest in `src/brain79/core/handoff_freshness.py` SHALL be assembled from the stage-0 OID map plus per-path hashing of dirty or untracked paths only, equal to the pre-change digest value for an identical tree.
- **R-4.2**: IF any git call feeding the code digest times out, THEN THE freshness result SHALL carry state `unverified`, `code_changed` set to `None`, and a reason containing the literal `code digest unavailable: timeout`.
- **R-A4.2**: IF any git call feeding the code digest times out, THEN THE freshness result SHALL carry state `unverified`, `code_changed` set to `None`, and a reason containing the literal `code digest unavailable: timeout`.
- **R-4.3**: WHEN `collect_wiki_lint_results()` in `src/brain79/core/lint.py` exceeds `TIMEOUT_SECONDS = 15.0`, THE result SHALL report `timeout_reached = True` and status `CRITICAL` regardless of other findings.
- **R-A4.3**: WHEN `collect_wiki_lint_results()` in `src/brain79/core/lint.py` exceeds `TIMEOUT_SECONDS = 15.0`, THE result SHALL report `timeout_reached = True` and status `CRITICAL` regardless of other findings.
- **R-4.4**: IF `git_dirty_paths()` times out during `orient()` in `src/brain79/core/orient.py`, THEN THE orient output SHALL contain a warning line naming the `2.0 s` timeout and the affected path-signal discovery.
- **R-A4.4**: IF `git_dirty_paths()` times out during `orient()` in `src/brain79/core/orient.py`, THEN THE orient output SHALL contain a warning line naming the `2.0 s` timeout and the affected path-signal discovery.
- **R-4.5**: IF `git ls-files` times out inside `WorkspaceIndex.build()`, THEN THE index SHALL record `git_ls_files_degraded = True` with a `degraded_reason` naming the `2.0 s` timeout, with `orient` and `ci-check` surfacing that reason in their outputs.
- **R-A4.5**: IF `git ls-files` times out inside `WorkspaceIndex.build()`, THEN THE index SHALL record `git_ls_files_degraded = True` with a `degraded_reason` naming the `2.0 s` timeout, with `orient` and `ci-check` surfacing that reason in their outputs.
- **R-4.6**: THE module-level `_FILE_HASH_CACHE` in `src/brain79/core/drift.py` SHALL hold at most `4096` entries with first-in-first-out eviction.
- **R-A4.6**: THE module-level `_FILE_HASH_CACHE` in `src/brain79/core/drift.py` SHALL hold at most `4096` entries with first-in-first-out eviction.
- **R-4.7**: THE module-level `_SCHEMA_CACHE` in `src/brain79/core/frontmatter.py` SHALL hold at most `128` entries with first-in-first-out eviction.
- **R-A4.7**: THE module-level `_SCHEMA_CACHE` in `src/brain79/core/frontmatter.py` SHALL hold at most `128` entries with first-in-first-out eviction.
- **R-4.8**: THE dictionaries inside `GitSessionCache` in `src/brain79/core/git_ops.py` SHALL each hold at most `4096` entries with first-in-first-out eviction.
- **R-A4.8**: THE dictionaries inside `GitSessionCache` in `src/brain79/core/git_ops.py` SHALL each hold at most `4096` entries with first-in-first-out eviction.

### Capability 5 — SQLite FTS5 lexical index for Signal 2

- **R-5.1**: THE FTS5 index in the new module `src/brain79/core/fts_index.py` SHALL be a derived-state SQLite database at `.brain-79/.cache/fts5.sqlite3`, excluded from brain79 scans in code, built with the standard library `sqlite3` module and a `porter unicode61` tokenizer over `title`, `headings`, `summary`, and `body` columns.
- **R-A5.1**: THE FTS5 index in the new module `src/brain79/core/fts_index.py` SHALL be a derived-state SQLite database at `.brain-79/.cache/fts5.sqlite3`, excluded from brain79 scans in code, built with the standard library `sqlite3` module and a `porter unicode61` tokenizer over `title`, `headings`, `summary`, and `body` columns.
- **R-5.2**: WHEN the FTS5 database is present and fresh, THE Signal 2 step of `rank_context_articles()` in `src/brain79/core/context.py` SHALL rank keyword candidates by BM25 with column weights `(0.0, 3.0, 2.0, 2.0, 1.0)` over `(path, title, headings, summary, body)`, breaking score ties by ascending article path.
- **R-A5.2**: WHEN the FTS5 database is present and fresh, THE Signal 2 step of `rank_context_articles()` in `src/brain79/core/context.py` SHALL rank keyword candidates by BM25 with column weights `(0.0, 3.0, 2.0, 2.0, 1.0)` over `(path, title, headings, summary, body)`, breaking score ties by ascending article path.
- **R-5.3**: IF FTS5 is unavailable in the `sqlite3` build, the database is corrupt or locked, or the fingerprint check finds the index stale during a read-only operation, THEN THE Signal 2 step SHALL fall back to the existing field-weighted TF-IDF ranking within the same call, exiting `0`.
- **R-A5.3**: IF FTS5 is unavailable in the `sqlite3` build, the database is corrupt or locked, or the fingerprint check finds the index stale during a read-only operation, THEN THE Signal 2 step SHALL fall back to the existing field-weighted TF-IDF ranking within the same call, exiting `0`.
- **R-5.4**: WHEN `session_commit` persists writes successfully, THE commit step SHALL rebuild or incrementally refresh the FTS5 index so that article stat fingerprints `(path, size, mtime_ns)` in the database equal the post-commit snapshot before the operation returns.
- **R-A5.4**: WHEN `session_commit` persists writes successfully, THE commit step SHALL rebuild or incrementally refresh the FTS5 index so that article stat fingerprints `(path, size, mtime_ns)` in the database equal the post-commit snapshot before the operation returns.
- **R-5.5**: WHILE the FTS5 database exists, THE index SHALL exclude at build time articles whose status or stability is in `INACTIVE_STATUSES`, paths where `is_index_path()` is true, and `SCHEMA.md`, while the TF-IDF fallback deprioritizes inactive articles by a `0.1` score factor instead of excluding them.
- **R-A5.5**: WHILE the FTS5 database exists, THE index SHALL exclude at build time articles whose status or stability is in `INACTIVE_STATUSES`, paths where `is_index_path()` is true, and `SCHEMA.md`, while the TF-IDF fallback deprioritizes inactive articles by a `0.1` score factor instead of excluding them.

### Capability 6 — Performance budgets and format freeze

- **R-6.1**: THE tier `M` `orient_task` p95 latency SHALL be at most `2.0 s` on the reference host defined in Q-1.
- **R-A6.1**: THE tier `M` `orient_task` p95 latency SHALL be at most `2.0 s` on the reference host defined in Q-1.
- **R-6.2**: THE tier `L` `orient_task` p95 latency SHALL be at most `4.0 s` on the reference host defined in Q-1.
- **R-A6.2**: THE tier `L` `orient_task` p95 latency SHALL be at most `4.0 s` on the reference host defined in Q-1.
- **R-6.3**: THE tier `M` `lint_strict` p95 latency SHALL be at most `15.0 s`, with the tier `L` `lint_strict` p95 latency at most `60.0 s`, each measured on the reference host defined in Q-1.
- **R-A6.3**: THE tier `M` `lint_strict` p95 latency SHALL be at most `15.0 s`, with the tier `L` `lint_strict` p95 latency at most `60.0 s`, each measured on the reference host defined in Q-1.
- **R-6.4**: THE tier `M` `ci_check_10` p95 latency SHALL be at most `22.0 s`, with the tier `L` `ci_check_10` p95 latency at most `30.0 s`, each measured on the reference host defined in Q-1.
- **R-A6.4**: THE tier `M` `ci_check_10` p95 latency SHALL be at most `22.0 s`, with the tier `L` `ci_check_10` p95 latency at most `30.0 s`, each measured on the reference host defined in Q-1.
- **R-6.5**: THE tier `M` peak RSS across measured operations SHALL be at most `256 MiB` (`268435456` bytes) on the reference host defined in Q-1.
- **R-A6.5**: THE tier `M` peak RSS across measured operations SHALL be at most `256 MiB` (`268435456` bytes) on the reference host defined in Q-1.
- **R-6.6**: THE tier `L` peak RSS across measured operations SHALL be at most `512 MiB` (`536870912` bytes) on the reference host defined in Q-1.
- **R-A6.6**: THE tier `L` peak RSS across measured operations SHALL be at most `512 MiB` (`536870912` bytes) on the reference host defined in Q-1.
- **R-6.7**: THE tier `M` MCP soak RSS growth over the 50-call soak SHALL be at most `32 MiB` (`33554432` bytes) on the reference host defined in Q-1.
- **R-A6.7**: THE tier `M` MCP soak RSS growth over the 50-call soak SHALL be at most `32 MiB` (`33554432` bytes) on the reference host defined in Q-1.
- **R-6.8**: THE tier `L` MCP soak RSS growth over the 50-call soak SHALL be at most `64 MiB` (`67108864` bytes) on the reference host defined in Q-1.
- **R-A6.8**: THE tier `L` MCP soak RSS growth over the 50-call soak SHALL be at most `64 MiB` (`67108864` bytes) on the reference host defined in Q-1.
- **R-6.9**: THE `silent_degradations` count SHALL be `0` at tiers `M` and `L` in the scale benchmark report on the reference host defined in Q-1.
- **R-A6.9**: THE `silent_degradations` count SHALL be `0` at tiers `M` and `L` in the scale benchmark report on the reference host defined in Q-1.
- **R-6.10**: THE `distractor-heavy` Recall@4 SHALL be at least `0.70` at tier `M` and at least `0.50` at tier `L` on the reference host defined in Q-1.
- **R-A6.10**: THE `distractor-heavy` Recall@4 SHALL be at least `0.70` at tier `M` and at least `0.50` at tier `L` on the reference host defined in Q-1.
- **R-6.11**: THE `explicit-paths` Recall@4 SHALL equal `1.0` at tiers `M` and `L` on the reference host defined in Q-1.
- **R-A6.11**: THE `explicit-paths` Recall@4 SHALL equal `1.0` at tiers `M` and `L` on the reference host defined in Q-1.
- **R-6.12**: WHILE both caches exist, THE committed tree SHALL show zero tracked-file changes attributable to cache creation, cache refresh, or cache deletion (`git status --porcelain --untracked-files=no` stays empty after a cache-only operation, with cache files appearing only as untracked entries).
- **R-A6.12**: WHILE both caches exist, THE committed tree SHALL show zero tracked-file changes attributable to cache creation, cache refresh, or cache deletion (`git status --porcelain --untracked-files=no` stays empty after a cache-only operation, with cache files appearing only as untracked entries).

## Interface and error contract

No new MCP tools (`MCP_TOOLS == 9` in `src/brain79/server.py`) and no new CLI subcommands (whitelist stays 27). New internal seams are `WorkspaceIndex.paths_by_prefix` bucket lookup, `detect_all_drift(..., only_articles: set[str] | None = None)`, `git_ls_files_stage0()` in `src/brain79/core/git_ops.py`, the cache module `src/brain79/core/content_hash_cache.py`, the FTS module `src/brain79/core/fts_index.py`, and `WorkspaceIndex.git_ls_files_degraded` / `degraded_reason` attributes (defaults `False` / `""`).

| Interface / input | Failure or edge condition | Expected behavior (`fail-closed` / fallback) | Exit code / exception |
|---|---|---|---|
| `find_matching_files()` with pattern `src/**/*.py` | Prefix `src/` present in buckets | Matcher runs only over bucket `src/` paths; result identical to full scan | Exit `0` |
| `find_matching_files()` with pattern `**/*.py` | Empty literal prefix | Matcher runs over all buckets; result identical to full scan | Exit `0` |
| `find_matching_files()` with intra-wiki pattern `features/*.md` | Wiki-relative normalization applies | Candidates drawn from the `.brain-79/features/` bucket after normalization; overlay paths included | Exit `0` |
| `run_ci_check()` with resolved diff | Article governs a changed file only via ripple | Scoped set includes it by fixpoint expansion; drift evaluated once for the union | Exit per enforcement (`1` strict failure, else `0`) |
| `run_ci_check()` with empty or unresolvable diff | No `--base`, no dirty paths, no `GITHUB_BASE_REF` | Full-corpus drift evaluation, pre-change behavior | Exit per enforcement |
| `run_ci_check()` diff resolution | `GitTimeoutError` from git diff calls | Propagates to dispatcher, stderr message, zero report file mutation beyond summary persistence | Exit `3` |
| OID cache read | Clean stage-0 path, OID hit | Returns cached `sha256:<16-hex>` without opening the file | Exit `0` |
| OID cache read | Dirty, untracked, conflicted, or unmapped path | Cache bypassed for that path; streaming hash used | Exit `0` |
| OID cache file `.brain-79/.cache/content-hashes.json` | Corrupt JSON, wrong `version`, or malformed entry | Offending entries discarded, recomputed in memory, operation continues | Exit `0` |
| `session_commit` cache persistence | `.cache/` unwritable or `os.replace` fails | Commit succeeds; receipt `warnings` gains `content-hash cache not persisted: <reason>` and/or `fts5 index not refreshed: <reason>` | Exit `0` |
| `compute_handoff_freshness()` code digest | Git timeout on `ls-files -s` or `status --porcelain` | State `unverified`, `code_changed = None`, reason contains `code digest unavailable: timeout`; never `fresh` | Exit `0` (advisory surface in `orient`) |
| `orient()` dirty-path discovery | `git_dirty_paths(timeout=2.0)` raises `GitTimeoutError` | Output gains `Warning: git dirty-path discovery timed out after 2.0s; path signals may be incomplete.` and `discovered_paths = []` | Exit `0` |
| `WorkspaceIndex.build()` | `git_ls_files(timeout=2.0)` raises `GitTimeoutError` | Filesystem fallback scan still runs; `git_ls_files_degraded = True`, `degraded_reason = "git ls-files timed out after 2.0s"`; `orient` prints it, `ci-check` adds issue `workspace_index_degraded` (warning) | Exit `0`, or `1` under `ci-check --enforcement strict` |
| `collect_wiki_lint_results()` | Elapsed exceeds `TIMEOUT_SECONDS = 15.0` | `timeout_reached = True`, status `CRITICAL`; `brain79 lint` fails and the text report shows `[timeout_reached: true]` | Exit `1` (`0` only when no CRITICAL outcome is reachable) |
| Signal 2 ranking | FTS5 missing, corrupt, locked, or stale on a read-only operation | Existing TF-IDF ranking runs in the same call; no `.cache/` writes | Exit `0` |
| Signal 2 ranking | FTS5 fresh | BM25 with weights `(0.0, 3.0, 2.0, 2.0, 1.0)`, ascending score then ascending path; Signal 1 `+100.0` path bonus and Signal 3 ADR expansion unchanged | Exit `0` |
| Any read-only surface | `.brain-79/.cache/` absent | Operation proceeds with cache misses or TF-IDF fallback; no directory is created | Exit `0` |

Pinned cache formats:

- **Content-hash cache**: path `.brain-79/.cache/content-hashes.json`; JSON object `{"version": 1, "entries": {"<oid>": "sha256:<16-hex>"}}` serialized with sorted keys, `indent=2`, LF endings, one trailing newline; writes go to a same-directory temporary file followed by `os.replace`; last writer wins and lost entries are recomputed on next miss.
- **FTS5 database**: path `.brain-79/.cache/fts5.sqlite3`; tables `articles` (virtual table `USING fts5(path UNINDEXED, title, headings, summary, body, tokenize = 'porter unicode61')`), `article_stat(path TEXT PRIMARY KEY, size INTEGER NOT NULL, mtime_ns INTEGER NOT NULL)`, and `meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)` carrying `index_version = "1"`; a database whose `index_version` is not `"1"` is treated as stale and rebuilt by the next persisting operation.
- **FTS5 query shape**: keywords come from the existing `extract_keywords()` step; each keyword becomes a double-quoted FTS5 phrase token inside one `MATCH` expression joined by `OR`; ranking uses `bm25(articles, 0.0, 3.0, 2.0, 2.0, 1.0)` ascending, then `path` ascending; the Signal 2 score added per hit is the negated BM25 value clamped at `0.0`, and hit reasons keep the matched keyword strings.

Diff-scoped drift set (Capability 2): `only_articles = changed_wiki_articles ∪ {active article : applies_to(pattern) matches any changed workspace file} ∪ ripple_closure(those articles)`, where `ripple_closure` repeatedly adds any active article whose `applies_to` matches a scoped article's wiki-relative path until no article is added; inactive articles never enter the set, and `updated_in_diff` ADR surfacing in `ci-check` is unchanged.

## Migration and rollout

- **Existing repositories**: no migration command is required or offered; caches appear only after the next `session_commit`, the committed `.brain-79/.gitignore` is never modified, and every read path works with caches absent.
- **Upgrade path**: none beyond upgrading the binary; `.brain-79/.cache/` is excluded from brain79 scans in code (Capability 1), so cache files may show as untracked git entries until a user ignores them locally, a trade-off accepted to keep the ADR-024 freeze intact.
- **Rollback safety**: reverting to the pre-Phase-22 binary leaves `.brain-79/.cache/` as inert untracked files, `drift.lock`, `SCHEMA.md`, and `.brain-79/.gitignore` byte-identical, and handoff digests still comparable because Capability 4 preserves digest values.
- **Roadmap re-mapping**: on closure, `.brain-79/architecture/roadmap-industrial-scale.md` is distilled to record Phase 22 shipped ahead of Phase 20 with its `0.22.0` placement; Q-5 owns the renumbering of the remaining entries.
- **Release mechanics**: the `0.22.0` version bump replays the mechanical parity in `.brain-79/features/version-governance.md` (`src/brain79/__init__.py.__version__`, README badge, root and wiki changelogs) at release time, outside the engine slices.
- **Benchmark warm-up and gating**: `scripts/run_scale_benchmark.py` setup gains one persisting warm-up invocation before measurement so tier `M`/`L` runs start with populated caches (exact surface decided in Q-2), and the harness deliverable makes tiers `M` and `L` gating in `benchmarks/scale/evaluator.py` and `scripts/run_scale_benchmark.py` instead of the current `S`/`M`-only gating, scopes `--fail-on-breach` enforcement to only the eleven Capability 6 budgets at `M` and `L`, and treats the concurrency metrics that `--mode measure` never produces (`throughput_pr_per_h`, `unresolved_index_or_lock_conflicts`, `silent_drift_articles`, `re_verified_share`) as non-gating via a named option in `evaluator.py` and `run_scale_benchmark.py`, so the pinned command exits `0` when those eleven budgets pass and exits non-zero on their breach without requiring verdicts for non-measured metrics.

## Execution slices

| Stage | Scope | AC coverage | Depends on |
|---|---|---|---|
| S1 | Directory-prefix bucket index in `drift.py`, `.cache/` exclusion from scans | AC-1, AC-2 | - |
| S2 | Diff-scoped `ci-check` drift, single-pass lint snapshot | AC-3, AC-4, AC-5 | S1 |
| S3 | Git-OID cache, incremental handoff digest, visible timeouts, bounded caches | AC-6, AC-7, AC-8, AC-9, AC-10, AC-11, AC-12 | S1 |
| S4 | FTS5 index build, refresh on `session_commit`, Signal 2 BM25 with TF-IDF fallback | AC-13, AC-14, AC-15 | S3 |
| S5 | Scale benchmark warm-up, `M`/`L` gating scoped to the eleven budgets (non-measured concurrency metrics non-gating) in `evaluator.py` and `run_scale_benchmark.py`, tier budgets, recall gates, format-freeze evidence | AC-16, AC-17, AC-18, AC-19 | S2, S4 |

## Acceptance criteria (Given / When / Then)

### AC-1 — Prefix matching parity with restricted candidate evaluation

- **Verifies**: R-1.1, R-A1.1, R-1.2, R-A1.2, R-1.3, R-A1.3
- **Method**: test
- **Test ref**: `tests/test_phase22_prefix_index.py::test_prefix_index_parity_and_candidate_restriction`
- **Given**: a synthetic workspace with files under `src/auth/`, `src/billing/`, and `.brain-79/features/`, indexed by `WorkspaceIndex.build()`.
- **When**: `find_matching_files()` runs for `src/auth/**/*.py`, `src/*.py`, `**/*.py`, `*.py`, `features/*.md`, the exact directory `src/billing`, and `docs/*.md` (a literal prefix with no bucket in this workspace) while `match_applies_to_pattern` calls are counted.
- **Then**: every result equals the pre-change full-scan result for the same pattern, patterns with literal prefixes resolving to an existing bucket evaluate the matcher only against paths under those prefixes, and `docs/*.md` falls back to all buckets with identical full-scan parity.

### AC-2 — Overlay paths are bucketed and cache files are invisible

- **Verifies**: R-1.4, R-A1.4, R-1.5, R-A1.5
- **Method**: test
- **Test ref**: `tests/test_phase22_prefix_index.py::test_overlay_paths_bucketed_and_cache_excluded`
- **Given**: a workspace containing `.brain-79/.cache/content-hashes.json` and `.brain-79/.cache/fts5.sqlite3`, built with `overlay_fs` holding a virtual `src/new/mod.py`.
- **When**: `WorkspaceIndex.build()` finishes and matching runs for `src/new/*.py` and `**/*.json`.
- **Then**: the overlay path matches from its bucket, and no `.brain-79/.cache/` path appears in `all_paths`, any bucket, or any match result.

### AC-3 — Diff-scoped ci-check evaluates drift once over the scoped union

- **Verifies**: R-2.1, R-A2.1, R-2.4, R-A2.4, R-2.5, R-A2.5
- **Method**: test
- **Test ref**: `tests/test_phase22_diff_scope.py::test_ci_check_scopes_drift_to_diff_and_ripple_fixpoint`
- **Given**: a wiki where article A governs `src/auth.py`, umbrella article U governs A by `applies_to`, and unrelated article B governs `src/other.py` with pre-existing drift.
- **When**: `run_ci_check()` runs with a diff touching only `src/auth.py` while `detect_all_drift()` calls are counted.
- **Then**: drift is evaluated exactly once, the scoped set contains A and U (fixpoint), B is absent from `drifted_articles`, and a second fixture with a changed wiki article includes that article itself.

### AC-4 — Unresolvable diff falls back to full-corpus drift

- **Verifies**: R-2.3, R-A2.3
- **Method**: test
- **Test ref**: `tests/test_phase22_diff_scope.py::test_ci_check_full_corpus_fallback_without_diff`
- **Given**: the AC-3 wiki on a clean tree with no `--base`, no dirty paths, and `GITHUB_BASE_REF` unset.
- **When**: `run_ci_check()` runs.
- **Then**: drift evaluation receives `only_articles = None` and B's pre-existing drift is reported exactly as before this spec.

### AC-5 — Organizational lint parses each article once

- **Verifies**: R-2.2, R-A2.2
- **Method**: test
- **Test ref**: `tests/test_phase22_lint_snapshot.py::test_lint_organizational_single_parse_per_article`
- **Given**: a wiki with at least 20 articles exercising several organizational rules, including one `error`-severity fixture.
- **When**: `lint_organizational()` runs with `parse_frontmatter` invocations counted per article path.
- **Then**: each article is parsed at most once, and the returned issue list equals the pre-change issue list for the same wiki.

### AC-6 — OID cache hit skips file reads and dirty paths bypass

- **Verifies**: R-3.1, R-A3.1, R-3.2, R-A3.2, R-3.3, R-A3.3
- **Method**: test
- **Test ref**: `tests/test_phase22_oid_cache.py::test_oid_hit_skips_read_and_dirty_path_bypasses`
- **Given**: a git repository with a committed clean file whose OID maps in the cache, plus the same file modified in the working tree in a second fixture.
- **When**: the digest path runs for both fixtures with file-open calls counted.
- **Then**: the clean fixture returns the cached digest with zero opens of the working file; the dirty fixture ignores the cache entry and returns the digest of the modified bytes.

### AC-7 — Cache persistence format and drift.lock stability

- **Verifies**: R-3.4, R-A3.4, R-3.6, R-A3.6
- **Method**: test
- **Test ref**: `tests/test_phase22_oid_cache.py::test_cache_format_and_drift_lock_unchanged`
- **Given**: a committed file hashed during a `session_commit` that also writes `drift.lock`.
- **When**: `.brain-79/.cache/content-hashes.json` and `.brain-79/drift.lock` are read back.
- **Then**: the cache parses as `{"version": 1, "entries": {...}}` with sorted keys mapping the stage-0 OID to a `^sha256:[0-9a-f]{16}$` value, and every `drift.lock` digest matches the digest produced with the cache deleted.

### AC-8 — Corrupt cache is discarded without failing the operation

- **Verifies**: R-3.5, R-A3.5
- **Method**: test
- **Test ref**: `tests/test_phase22_oid_cache.py::test_corrupt_cache_entries_discarded`
- **Given**: three cache fixtures covering invalid JSON, `"version": 99`, and one malformed entry beside one valid entry.
- **When**: digest computation and one `session_commit` run against each fixture.
- **Then**: every operation exits `0` with correct digests, and the next persisting write replaces the file with a valid version-`1` document.

### AC-9 — Read-only surfaces never write caches; persisting writes warn on failure

- **Verifies**: R-3.7, R-A3.7
- **Method**: test
- **Test ref**: `tests/test_phase22_oid_cache.py::test_read_only_surfaces_never_write_cache_and_commit_warns`
- **Given**: a wiki with caches absent, then a second wiki whose `.cache/` path is an unwritable regular file.
- **When**: `orient`, `compute_stats`, `run_ci_check`, `collect_wiki_lint_results`, and `get_context` run on the first wiki; `session_commit` runs on the second.
- **Then**: the first wiki gains no file under `.brain-79/.cache/` (the Phase 17 zero-mutation snapshot stays equal), and the second commit succeeds with the pinned `warnings` entries for unpersisted caches.

### AC-10 — Incremental handoff digest parity and timeout classification

- **Verifies**: R-4.1, R-A4.1, R-4.2, R-A4.2
- **Method**: test
- **Test ref**: `tests/test_phase22_timeout_contract.py::test_code_digest_parity_and_timeout_unverified`
- **Given**: a repository with clean, dirty, deleted, and symlinked paths, plus a fixture whose git calls raise `GitTimeoutError`.
- **When**: the code digest is computed on the first fixture, and `compute_handoff_freshness()` runs on the second.
- **Then**: the clean-tree digest equals the value produced by the pre-change `git hash-object --stdin-paths` algorithm computed independently in the test, and the timeout fixture yields state `unverified`, `code_changed = None`, and a reason containing `code digest unavailable: timeout`.

### AC-11 — Lint, orient, and index timeouts are visible with pinned exits

- **Verifies**: R-4.3, R-A4.3, R-4.4, R-A4.4, R-4.5, R-A4.5
- **Method**: test
- **Test ref**: `tests/test_phase22_timeout_contract.py::test_timeout_surfaces_lint_orient_and_index`
- **Given**: fixtures that force `TIMEOUT_SECONDS` expiry in lint, `GitTimeoutError` from `git_dirty_paths`, and `GitTimeoutError` from `git_ls_files` during index build.
- **When**: `collect_wiki_lint_results()`, `orient()`, `WorkspaceIndex.build()`, and `run_ci_check()` execute on the respective fixtures.
- **Then**: lint reports `timeout_reached = True` with status `CRITICAL` and the CLI-mapped exit `1`; orient output contains the pinned `2.0s` dirty-path warning; the index carries `git_ls_files_degraded = True` with the pinned reason, surfaced by both orient output and the `workspace_index_degraded` ci-check issue.

### AC-12 — In-process caches stay within pinned bounds

- **Verifies**: R-4.6, R-A4.6, R-4.7, R-A4.7, R-4.8, R-A4.8
- **Method**: test
- **Test ref**: `tests/test_phase22_timeout_contract.py::test_module_caches_are_bounded_fifo`
- **Given**: a long-lived process inserting `5000` distinct file-hash keys, `200` distinct schema mtimes, and `5000` distinct `GitSessionCache` keys.
- **When**: cache sizes are inspected after the insertions and after re-inserting the oldest key.
- **Then**: `_FILE_HASH_CACHE` holds at most `4096` entries, `_SCHEMA_CACHE` at most `128`, each `GitSessionCache` dictionary at most `4096`, and evicted keys miss on lookup while survivors hit.

### AC-13 — FTS5 BM25 ranking and Signal 1 dominance

- **Verifies**: R-5.1, R-A5.1, R-5.2, R-A5.2
- **Method**: test
- **Test ref**: `tests/test_phase22_fts5_index.py::test_fts5_bm25_ranking_preserves_signal1_dominance`
- **Given**: a wiki whose FTS5 index was built by a `session_commit`, with one article matching a touched path via `applies_to` and two articles matching only by keywords.
- **When**: `rank_context_articles()` runs with both the touched path and the keywords.
- **Then**: the path-matched article ranks first, keyword-only ordering follows BM25 with the pinned column weights and path tie-break, and the database file exists at `.brain-79/.cache/fts5.sqlite3`.

### AC-14 — FTS5 fallback and stale-index refresh

- **Verifies**: R-5.3, R-A5.3, R-5.4, R-A5.4
- **Method**: test
- **Test ref**: `tests/test_phase22_fts5_index.py::test_fts5_fallback_and_session_commit_refresh`
- **Given**: a corrupt database fixture, a missing-FTS5 simulation, and a fresh index made stale by editing one article on disk.
- **When**: `get_context()` runs read-only on the first two fixtures, then `session_commit` persists an edit on the third.
- **Then**: the first two calls return the TF-IDF ranking with exit `0` and create no cache files, and after the commit the `article_stat` fingerprints equal the post-commit snapshot and BM25 ranking reflects the edit.

### AC-15 — FTS5 storage is derived stdlib state with explicit exclusion filtering

- **Verifies**: R-5.5, R-A5.5
- **Method**: test
- **Test ref**: `tests/test_phase22_fts5_index.py::test_fts5_stdlib_only_and_inactive_excluded`
- **Given**: a wiki containing one `inactive`-status article, one `SCHEMA.md`, and one index file at `topics/INDEX.md`, with `pyproject.toml` dependency lists recorded before the run.
- **When**: the index is built and `git status --porcelain` plus import inspection run.
- **Then**: none of the excluded files (the inactive article, `SCHEMA.md`, or `topics/INDEX.md`) is queryable in the index, the database path is untracked by git and excluded from `WorkspaceIndex` scans in code, `src/brain79/core/fts_index.py` imports only the standard library, and `pyproject.toml` is byte-identical.

### AC-16 — Tier M and L latency budgets on the reference host

- **Verifies**: R-6.1, R-A6.1, R-6.2, R-A6.2, R-6.3, R-A6.3, R-6.4, R-A6.4
- **Method**: ci
- **Test ref**: `scripts/run_scale_benchmark.py --mode measure --tiers M,L --out phase22-scale --fail-on-breach`
- **Given**: generated tier `M` (120 articles, 10k files) and tier `L` (500 articles, 50k files) workloads on the Q-1 reference host, warmed up per the rollout section.
- **When**: the scale benchmark measures `orient_task`, `lint_strict`, and `ci_check_10` and emits `results.json`.
- **Then**: tier `M` p95 values are at most `2.0 s`, `15.0 s`, and `22.0 s` respectively, tier `L` p95 values are at most `4.0 s`, `60.0 s`, and `30.0 s` respectively, and `--fail-on-breach` enforces only the eleven Capability 6 budgets at `M` and `L` (concurrency metrics never produced by `--mode measure` are non-gating), so the command exits `0` when those budgets pass and non-zero on any latency breach among them.

### AC-17 — RSS and soak budgets on the reference host

- **Verifies**: R-6.5, R-A6.5, R-6.6, R-A6.6, R-6.7, R-A6.7, R-6.8, R-A6.8
- **Method**: ci
- **Test ref**: `scripts/run_scale_benchmark.py --mode measure --tiers M,L --out phase22-scale --fail-on-breach`
- **Given**: the same warmed tier workloads and the 50-call MCP stdio soak from `benchmarks/scale/soak.py`.
- **When**: the benchmark records per-operation peak RSS and soak RSS growth.
- **Then**: tier `M` peak RSS stays at most `268435456` bytes with soak growth at most `33554432` bytes, tier `L` peak RSS stays at most `536870912` bytes with soak growth at most `67108864` bytes, and `--fail-on-breach` covers only the eleven Capability 6 budgets at `M` and `L`, exiting non-zero if any RSS or soak budget among them breaches and `0` when they all pass, regardless of non-measured concurrency verdicts.

### AC-18 — Timeout integrity and recall gates

- **Verifies**: R-6.9, R-A6.9, R-6.10, R-A6.10, R-6.11, R-A6.11
- **Method**: ci
- **Test ref**: `scripts/run_scale_benchmark.py --mode measure --tiers M,L --out phase22-scale --fail-on-breach`
- **Given**: the tier workloads plus the synthetic retrieval queries generated per tier (the `--mode measure` tier retrieval covers the recall requirements; no anchor corpus is loaded).
- **When**: the benchmark evaluator scores degradations and Recall@4 per class.
- **Then**: `silent_degradations` is `0` at `M` and `L`, `distractor-heavy` Recall@4 is at least `0.70` at `M` and `0.50` at `L`, `explicit-paths` Recall@4 equals `1.0` at `M` and `L`, and `--fail-on-breach` covers only the eleven Capability 6 budgets at `M` and `L`, exiting non-zero on any timeout-integrity or recall breach among them and `0` when they pass, regardless of non-measured concurrency verdicts.

### AC-19 — Cache operations leave the tracked tree untouched

- **Verifies**: R-6.12, R-A6.12
- **Method**: test
- **Test ref**: `tests/test_phase22_perf_budgets.py::test_cache_operations_leave_tracked_tree_clean`
- **Given**: a committed wiki and a clean `git status --porcelain --untracked-files=no` baseline.
- **When**: `session_commit` populates both caches, both cache files are deleted, and `session_commit` repopulates them.
- **Then**: `git status --porcelain --untracked-files=no` stays empty throughout, `drift.lock` bytes equal the pre-cache bytes for the same writes, `.brain-79/.gitignore` stays byte-identical, and `.brain-79/.cache/` files appear only as untracked entries.

## Wiki impact map

| New or modified code paths | Target `.brain-79/` article | Action (`create` / `update` / `verify`) |
|---|---|---|
| `src/brain79/core/drift.py`, `src/brain79/core/content_hash_cache.py` | `features/transitive-drift-and-ripple-guards.md` | `update` |
| `src/brain79/core/ci_check.py`, `src/brain79/core/lint.py`, `src/brain79/core/lint_organizational.py` | `features/lifecycle-hooks-and-ci-gate.md` | `update` |
| `src/brain79/core/git_ops.py`, `src/brain79/core/ast_guards/orchestrator.py` | `features/polyglot-ast-guards-and-stats.md` | `update` |
| `src/brain79/core/handoff_freshness.py`, `src/brain79/core/orient.py` | `decisions/adr-025-session-transition-feature-removal.md` | `update` |
| `src/brain79/core/context.py`, `src/brain79/core/fts_index.py` | `features/hot-path-performance.md` | `create` |
| `benchmarks/scale/evaluator.py`, `scripts/run_scale_benchmark.py` | `architecture/benchmark-harnesses.md` | `update` |
| `src/brain79/__init__.py`, `CHANGELOG.md` | `features/version-governance.md` | `update` |
| `specs/2026-12-phase-22-hot-path-performance-engine.md` | `architecture/roadmap-industrial-scale.md` | `update` |

## Verification gate

All commands must pass with exit code `0` before transitioning status to `implemented`:

```bash
uv run pytest -q tests/test_phase22_prefix_index.py tests/test_phase22_diff_scope.py tests/test_phase22_lint_snapshot.py tests/test_phase22_oid_cache.py tests/test_phase22_timeout_contract.py tests/test_phase22_fts5_index.py tests/test_phase22_perf_budgets.py
uv run pytest -q tests/test_specs_governance.py
uv run pytest -q tests/test_drift.py tests/test_phase14_ci_check_and_hooks.py tests/test_lint_organizational.py tests/test_handoff_freshness.py tests/test_context.py tests/test_phase15_stats.py
uv run mypy src tests
bash smoke.sh
uv run brain79 lint --strict
uv run brain79 ci-check --enforcement strict
uv run brain79 doctor --format json > doctor_report.json || true
uv run python -m tests.test_ci_workflow --validate-doctor doctor_report.json
```

- Frozen `verification_commands` (from frontmatter) must all exit `0`; the doctor pair mirrors `.github/workflows/ci.yml` exactly (JSON redirect with exit-swallow, then `tests.test_ci_workflow --validate-doctor`) so a fresh-checkout `git_hooks` warning is allowlisted by the validator instead of failing the gate.
- Tier `M`/`L` budget evidence for AC-16 through AC-18 comes from `scripts/run_scale_benchmark.py --mode measure --tiers M,L --out phase22-scale --fail-on-breach` on the Q-1 reference host, recorded as a closure artifact because absolute-second assertions are not portable to shared CI runners; that command enforces `--fail-on-breach` against only the eleven Capability 6 budgets at `M` and `L` (the S5 deliverable makes tier `L` gating alongside `M` and treats the concurrency metrics `--mode measure` never produces as non-gating), exiting `0` when those eleven budgets pass and non-zero on their breach, with no verdict required for non-measured metrics.
- Canonical hash: read the file as utf-8, normalize CRLF to LF, replace the value on the `frozen_sha256:` line with `PENDING`, then take the sha256 hex digest of the resulting bytes.

## Risks and rollback

- **Risk**: an incorrect prefix rule silently drops governing articles from drift results. Detection: AC-1 parity against the full-scan oracle over the pinned pattern table, plus the existing drift suites in the verification gate.
- **Risk**: diff-scoping misses drift for articles outside the scoped union (for example corpus-wide lint advisories triggered by a diff). Detection: AC-3/AC-4 fixtures and the unchanged full lint pass inside `ci-check`; rollback is setting `only_articles = None`.
- **Risk**: a stale or wrong OID mapping returns a digest for different bytes, corrupting drift verdicts. Detection: dirty-path bypass plus AC-6/AC-7 byte-level comparisons against cache-deleted runs.
- **Risk**: FTS5 BM25 reorders Signal 2 enough to regress retrieval quality below Phase 18 anchor results. Detection: AC-13 ordering fixtures and the AC-18 recall gates, with TF-IDF retained as the in-call fallback.
- **Risk**: cache writes race between concurrent MCP processes and lose entries. Detection: AC-9 failure injection; the pinned last-writer-wins `os.replace` rule bounds the damage to recomputation on the next miss.
- **Rollback**: revert the Phase 22 commits; `.brain-79/.cache/` becomes inert untracked state, `drift.lock`, `SCHEMA.md`, and `.brain-79/.gitignore` remain byte-identical, and handoff digests stay comparable across the revert.

## Amendments

| Date | Author | Change summary | Impacted IDs |
|---|---|---|---|
| 2026-12-17 | xilax79 (owner, via coordinator) | Lower tier L distractor-heavy Recall@4 floor 0.60 -> 0.50 (R-6.10/R-A6.10, AC-18): under the pinned pure-BM25 Signal-2 aggregation (R-5.2), pinned BM25 yields ranks 2, 2, 6, 7 = 2/4 = 0.50 (unchanged from the Phase 18 baseline), and strict field dominance (tracing query: distractor equal-or-greater in every field) prevents inverting the expected/distractor pair under any monotone scoring; reaching 0.60 would require changing the R-5.2 aggregation contract (a per-term max-field monotone variant reaches 3/4 arithmetically but is a different contract — recorded as future research, not adopted). Evidence: `.brain-79/topics/distractor-recall-ceiling.md` (scoped field-count proof, ruled-out variants, future research); alignment commits `61a69e8` (evaluator tier L constant 0.50 + H-5 threshold derived from _TIER_BUDGETS), `29395a4` (pinned benchmark rerun under the amended floor: 16/16 PASS, phase22-scale/results.json + report.md), `d323c5c` (living manuals via session_commit). Tier M floor 0.70 and all other budgets unchanged. | R-6.10, R-A6.10, AC-18 |

- 2026-12-16: Lifecycle transition to approved via close_spec.sh; Reason: owner approval via close_spec.sh; Re-freeze: Yes - see frozen_sha256 -
- 2026-12-17: Lifecycle transition to implemented via close_spec.sh; Reason: Owner approval 2026-12-17: internal engine phase verified by full regression and E2E suites green (full pytest exit 0, smoke 43/0); approval automatic per owner instruction; Re-freeze: Yes - see frozen_sha256 -
## Adversarial review log

| Round | Reviewer | Verdict | Pre-existing | Introduced-by | Findings and dispositions |
|---|---|---|---|---|---|
| 1 | pi/opencode-go/deepseek-v4.1-flash@high | CHANGES | 1 | 6 | SP-1 blocker PATCH: drop the `.cache/` `.gitignore` registration decision (keep `.cache/` out of committed `.brain-79/.gitignore` per ADR-024 freeze; regenerate-code exclusion only), delete false Migration/Upgrade sync claims and the update-project lock constraint wording. SP-2 pre-existing coordinator-fixed (evidence relocated to untracked `.squad/spec79/`, prompts scrubbed; governance/smoke green). SP-3 PATCH: doctor frozen line replaced by exact CI allowlist form. SP-4 PATCH: add `tests/test_phase22_perf_budgets.py` to verification_commands and Verification gate. SP-5 PATCH: pin runnable benchmark command (`--out`, `--fail-on-breach`) and make M/L gating a named deliverable with exit contract in AC-16..18. SP-6 PATCH(R-5.5): explicit exclusion rule (INACTIVE_STATUSES, index paths, SCHEMA.md), remove `get_wiki_snapshot()` attribution. SP-7 PATCH(R-1.2): wiki-relative prefix normalization via `wiki_rel`/`known_wiki_prefixes` plus all-buckets fallback. Report: `.squad/spec79/2026-12-phase-22-hot-path-performance-engine/review-round-1.md` (commit `3ccabb9`). |
| 2 | pi/opencode-go/deepseek-v4.1-flash@high | CHANGES | 0 | 3 | SP-1 PATCH: pin `--out phase22-scale` (parent exists on fresh checkout) in AC-16..18 Test refs and Verification gate. SP-2 PATCH: state `--fail-on-breach` enforces only R-6.1..R-6.11 at M/L with non-measured concurrency metrics non-gating (named deliverable), exit contract in rollout line, AC-16..18 and gate. SP-3 PATCH: scope R-6.9/R-A6.9 and AC-18 to tiers M/L (drop S). SP-4 minor PATCH: no-bucket pattern (`docs/*.md`) in AC-1 When/Then. SP-5 minor PATCH: index-file fixture in AC-15 Given/Then. SP-6 minor PATCH: remove anchor corpus from AC-18 Given. Report: `.squad/spec79/2026-12-phase-22-hot-path-performance-engine/review-round-2.md` (commit `f63128c`). |
| 3 | pi/opencode-go/deepseek-v4.1-flash@high | PASS | 0 | 0 | Round-2 SP-1..SP-6 verified patched in fix-s1-c2 (`cfc1b2d9`): benchmark `--out phase22-scale` parent exists, `--fail-on-breach` exit contract scoped to R-6.1..R-6.11 at M/L, R-6.9 scoped M/L, AC-1/AC-15/AC-18 fixtures corrected; 0 blockers, 0 majors, 0 minors. Report: `.squad/spec79/2026-12-phase-22-hot-path-performance-engine/review-round-3.md` (commit `b6c591c`). Frozen by coordinator after this PASS; owner approval pending (status stays `draft`). |
| 4 | pi/opencode-go/deepseek-v4.1-flash@high | PASS | 0 | 0 | Amendment round 2 (confirmatory, 2026-12-17): AM1-1..AM1-5 resolved — rationale scoped to the pinned BM25 contract (per-term max-field 3/4 variant recorded as unadopted R-5.2 research), real alignment commits cited (61a69e8, 29395a4, d323c5c), evaluator/artifacts/manuals aligned at the amended 0.50 floor (16/16 PASS), summary counts 6/7/13/9, last_updated bumped; 0 findings. Report: `.squad/spec79/2026-12-phase-22-hot-path-performance-engine/review-amendment-2.md`. Re-frozen by coordinator after this PASS. |

## Closure checklist

- [x] All ACs verified with recorded evidence
- [x] Verification gate passes on a clean tree
- [x] Spec moved to `specs/archive/` with a closed status
- [x] Living manuals updated where the project keeps them (for example `.brain-79/` when present)
- [x] Closure motive: Owner approval 2026-12-17: internal engine phase verified by full regression and E2E suites green (full pytest exit 0, smoke 43/0); approval automatic per owner instruction
- [x] Evidence pruned at closure: none
- [x] Evidence remainder archived to specs/archive/2026-12-phase-22-hot-path-performance-engine/evidence/

## Wiki distillation checklist (post-implementation)

- [x] Execute every row in `## Wiki impact map` (`<= 20 KB`, non-overlapping `applies_to`).
- [x] Populate `Test ref` on every `AC-*` entry and ensure all amendments are recorded in `## Amendments`.
- [x] Resolve Q-1 through Q-5 before approval; record the decisions in `## Open questions`.
- [x] Re-map roadmap versions for the remaining phases and record the `0.22.0` placement in `.brain-79/architecture/roadmap-industrial-scale.md` (physical roadmap edit lands at S5 closure).
- [x] Set frontmatter `status: implemented` and move this file to `specs/archive/`.
