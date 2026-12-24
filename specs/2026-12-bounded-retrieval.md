---
spec_schema: 2
spec_id: SPEC-202612-bounded-retrieval
title: Bound retrieval with hard caps, weighted expansion, and an exact orient budget
kind: bugfix
status: in_progress
owner: xilax79
last_updated: 2026-12-22
dossier: specs/evidence/2026-12-bounded-retrieval/dossier.md
depends_on: [SPEC-202612-product-governance-mechanisms]
superseded_by:
context_refs:
  - docs/wiki-quality-plan-implementation.md
  - docs/wiki-quality-audit-2026-12.md
  - .brain-79/decisions/adr-010-orient-and-3-signal-context-ranking.md
  - .brain-79/decisions/adr-024-on-disk-format-stability-and-hierarchical-index.md
  - .brain-79/decisions/adr-026-spec79-schema-2-contract.md
  - .brain-79/features/transitive-drift-and-ripple-guards.md
  - src/brain79/core/context.py
  - src/brain79/core/orient.py
verification_commands:
  - uv run brain79 lint --strict
  - uv run brain79 ci-check --enforcement strict
  - uv run pytest -q tests/test_bounded_retrieval.py
  - uv run pytest -q tests/test_specs_governance.py
  - uv run pytest -q tests/test_transitive_drift_and_ripple.py::test_golden_wiki_blueprint_verification
  - uv run pytest -q tests/test_phase11_release_docs.py tests/test_public_readiness.py
  - uv run pytest -q
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-bounded-retrieval.md --specs-root specs
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-product-governance-mechanisms.md --specs-root specs
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-scar-eradication-roadmap-compaction.md --specs-root specs
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-spec-contract-reconciliation.md --specs-root specs
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-phase-20-pypi-distribution.md --specs-root specs
  - bash scripts/check_test_totals.sh
  - bash smoke.sh
adversarial:
  status: passed
  reviewer: pi/opencode-go/subq-savant-1.4-free@high
  rounds: 27
frozen_sha256: dcee6d1faaf832e438a6753ad2aff52149b05d006613863be067dfd4f6a7d55c
---

# Bound retrieval with hard caps, weighted expansion, and an exact orient budget

## Invariants and non-goals

- Content sync (E5) and generator process rules (E6) stay out of scope; no `schema_version`, package-version, or `main` change; nothing is pushed; rollback is a plain revert of the stage merge.
- Primary scores stay unchanged: signal 1 adds `100.0` per matching `applies_to` pattern; signal 2 TF-IDF and FTS5 BM25 branches keep their current scoring, keywords, and freshness rules.
- Public signatures of `rank_context_articles`, `get_context`, and `orient` stay byte-identical; the foundational anchor and unread-active tail behaviors stay, subject only to C-11..C-14 accounting.
- All other spec files stay byte-identical (legacy opencode validator debt in dossier); this spec stays `in_progress` until the E6 UAT.

## Behavioral contract

- **C-1**: THE effective cap `N` SHALL be: in `rank_context_articles`, `top_n` if `top_n > 0` else `4`; in `get_context`, `top_n` if `top_n > 0` else `3` passed to the ranker; in `orient`, `max_articles` if `max_articles > 0` else `4`; `N >= 1` always.
- **C-2**: WHEN `rank_context_articles` returns, THE list SHALL contain at most `N` entries in total, counting signal-1 primaries, signal-2 primaries, and signal-3 expansions together.
- **C-3**: WHEN `orient` returns, THE ranked articles surfaced as inlined `=== Article:` blocks plus mandatory-manifest entries SHALL total at most `N`; the foundational anchor section or pointer line and the unread-active tail SHALL sit outside this count and inside C-10.
- **C-4**: WHEN `get_context` renders, THE numbered entries SHALL total at most `N` in the ranked branch and in the no-keyword fallback branch, and THE ranked-branch entry count SHALL equal `len(rank_context_articles(task=..., paths=..., wiki_root=<same>, top_n=N))` with the same `wiki_root` and the effective `N` from C-1.
- **C-5**: THE primary ordering SHALL be score descending, then wiki-relative POSIX path ascending; THE former inactive-last tuple key SHALL be removed, and inactive deprioritization SHALL remain only the existing `0.1` TF-IDF score factor (the FTS5 branch SHALL stay unchanged).
- **C-6**: THE expansion source pool SHALL be the first `N` primaries under C-5 (every primary when fewer than `N` exist); sources beyond that pool SHALL contribute no expansion.
- **C-7**: WHEN a source links a `decisions/` article through `related` or outgoing links and the existing accepted-status gate passes, THE expansion score SHALL be `min(25.0, 0.25 * S)` where `S` is the maximum primary score among source-pool primaries linking that article; THE flat `50.0` assignment SHALL be removed.
- **C-8**: THE expansion set SHALL exclude every article already in the primary candidate set (primaries with score above `0`) at any rank, SHALL contain each linked decision at most once, and SHALL keep reason `graph:1-hop ADR expansion`.
- **C-9**: THE final ranking SHALL merge all primaries and expansions, sort by score descending, then primary-before-expansion, then path ascending, and truncate to `N`; returned scores SHALL be non-increasing, and no expansion SHALL rank above any primary carrying a `path:` reason.
- **C-10**: THE length of the string returned by `orient` SHALL be at most `64000` characters (`MAX_ORIENT_INLINE_CHARS` unchanged) on the C-17 regression set and on the C-24 budget fixtures, counting index, schema, drift alerts, inlined blocks, manifest, anchor, and unread tail.
- **C-11**: WHEN `orient` decides inline versus manifest, THE accounted length SHALL be the exact newline-joined length of sections already emitted plus a simulation of every remaining part in order under the assumption that the candidate inlines: manifest candidates per C-12/C-13 decided per C-13 anchor rule (anchor candidate baseline-free; pointer baseline counted only once the anchor is unsurfaced), the C-13 overflow line when any candidate is omitted (shed per C-13), the anchor pointer or section per C-13 considered only after the manifest outcome, and the unread tail from the exact surfaced set (inlined plus emitted entries, omitted unsurfaced); THE candidate SHALL inline only when the simulated total is at most `64000`.
- **C-12**: WHEN the manifest is emitted, THE entries SHALL appear in ranked order; once manifesting starts every later ranked article SHALL be processed as a manifest candidate in ranked order (emission or omission decided by C-13), and THE first article SHALL be inlined only under the C-11 fit test (otherwise it becomes the first manifest candidate).
- **C-13**: WHEN manifesting, THE emitted entries SHALL be a ranked prefix (first non-fitting candidate omitted, forcing later omissions), where the fit total SHALL be the complete recomputed output length (emitted sections, framing, prefix entries, overflow `k>0`, pointer baseline (anchor rule), exact-set tail); entries SHALL shed from the end (`k` incremented) until total is at most `64000` or none remain; THE overflow line `+<k> more governing articles in INDEX.md` SHALL appear only when `k>0`, framing only with an emitted entry; omitted entries SHALL be unsurfaced for the tail, anchor section surfaced, pointer not; THE anchor SHALL be suppressed only when surfaced (inlined/emitted), its ranked candidate decided baseline-free, baseline counting later once unsurfaced (unranked/ranked-omitted); section replaces pointer only when no entry was emitted and it fits after other parts, else the pointer, counted in the total, SHALL stand iff total is at most `64000`, otherwise omitted.
- **C-14**: WHEN no task and no effective paths are present, THE unscoped anchor path SHALL keep its exact-fit check against `64000` and THE unread tail SHALL NOT be emitted.
- **C-15**: WHEN `get_context` finds an empty wiki snapshot, THE return SHALL be exactly `No valid articles found in the wiki.`
- **C-16**: WHEN `get_context` renders ranked results, THE lines SHALL be `# Context Retrieval Report`, `<!-- Ranking: 3-signal engine (path + keyword + graph expansion) -->`, `Query original: "<task>"`, optional `Paths: ...`, blank, `## Most relevant articles:`, then `<i>. \`<rel>\` (Score: <score:.2f>) - Hits: ...` per entry; with no entries the body line SHALL be `No articles matched the query.`; WHEN ranked results are empty, no valid keywords were extracted, and no paths were given, THE fallback lines SHALL be `# Context Retrieval Report`, `FALLBACK MODE (no valid keywords in query)`, `Query original: "<task>"`, `Keywords detected: (none)`, blank, `## Recent articles (fallback):`, then `<i>. \`<rel>\` (Score: N/A)` per entry; no Spanish user-facing string SHALL remain in `get_context`.
- **C-17**: THE 14 audit cases SHALL be frozen: D1 `Remove the handoff feature and its CLI commands`, D2 `Add a polyglot AST guard for public function signatures`, D3 `Fix CI check drift gate on a pull request`, D4 `Migrate the wiki schema and hierarchical indexes`, D5 `Author an external feature specification with requirements and acceptance criteria`, S0b `src/brain79/core/orient.py`, S1 `nueva regla de lint de cobertura` + `lint_organizational.py`, S2 `falsos positivos de drift transitivo` + `drift.py`, S3 `exponer nueva herramienta MCP` + `server.py`, S4 `optimizar hot path de orient/context` + `orient.py`,`context.py`, S5 `bump de versión y changelog` + `__init__.py`,`pyproject.toml`, S6 `locks en Windows` + `locks.py`, S7 `cambiar el schema declarativo` + `frontmatter.py`,`.brain-79/SCHEMA.md` (core/ except S3 `src/brain79/server.py`, S5 `src/brain79/__init__.py`+`pyproject.toml`, S7 `.brain-79/SCHEMA.md`); X `enforce sentence case in documentation headings`.
- **C-18**: THE regression tests in `tests/test_bounded_retrieval.py` SHALL force the TF-IDF signal-2 path by monkeypatching `fts_index.db_path_for` to a nonexistent path and SHALL pin git dirty-path discovery to `[]`; THE C-26 dirty-discovery call in `tests/test_transitive_drift_and_ripple.py` SHALL run unpinned against its dirty fixture tree; THE dossier records why (fresh clones lack `.cache/fts5.sqlite3`, the audit limitation).
- **C-19**: THE tests `test_retrieval_caps_bound_total_at_1_2_4_8` and `test_orient_regression_budget_never_exceeds_64000` SHALL assert for every C-17 case: rank counts at caps `1,2,4,8` are at most the cap and exactly `1` at cap `1`; `orient` at defaults is at most `64000` chars with at most `4` ranked articles surfaced; returned rank scores are non-increasing.
- **C-20**: THE test `test_retrieval_regression_governors_in_first_two_on_path_queries` SHALL assert the pinned governor within the first two rank entries at `top_n=4` for S0b `features/project-upgrade-and-multi-harness-doctor.md`, S1 `features/organizational-enforcement.md`, S2 `features/transitive-drift-and-ripple-guards.md`, S3 `architecture/mcp-server.md`, S4 `features/transitive-drift-and-ripple-guards.md`, S5 `features/version-governance.md`, S6 `features/cross-platform-and-lock-isolation.md`, S7 `features/organizational-enforcement.md`.
- **C-21**: THE tests `test_retrieval_regression_keyword_governors_present` and `test_orient_without_task_stays_lean_on_repository_wiki` SHALL assert: D2 `features/polyglot-ast-guards-and-stats.md` in the first two at `top_n=4`; D2 `decisions/adr-022-polyglot-ast-guards-and-context-stats.md`, D4 `decisions/adr-024-on-disk-format-stability-and-hierarchical-index.md`, D5 `decisions/adr-019-external-specs-and-requirements-standard.md` each within `top_n=8`; and unscoped `orient` on the repository wiki at most `8192` chars.
- **C-22**: THE tests `test_expansion_weighting_formula_and_ceiling`, `test_expansion_deduplicates_against_primaries`, and `test_expansion_never_outranks_signal1_primary` SHALL assert on synthetic fixtures: an expansion retained beside its source scores exactly `min(25.0, 0.25 * source_score)`; a decision that is itself a primary appears once with its primary score; a path-bound source (`100.0` floor) ranks above its linked expansion.
- **C-23**: THE test `test_context_text_english_monotonic_and_count_matches_rank` SHALL assert the C-16 ranked lines, non-increasing displayed numeric scores, no pinned Spanish marker (`Artículos`, `No hay`, `Keywords detectados`, `No se encontraron`, `Ranking matemático`), and entry count equal to rank length under C-4; THE test `test_context_fallback_and_empty_wiki_english` SHALL assert the C-15 exact return, the C-16 fallback lines, fallback entry count at most `N`, and no pinned Spanish marker.
- **C-24**: THE test `test_orient_budget_manifest_and_surfaced_counts_on_large_fixture` SHALL assert on a synthetic oversized fixture (at least 8 ranked articles whose blocks exceed `64000` together): total length at most `64000`, ranked surfaced count at most the `max_articles` argument, manifest entries in ranked order, and the C-13 overflow line present exactly when entries were omitted.
- **C-25**: THE test `test_retrieval_help_text_states_hard_cap` SHALL assert the CLI help rendered with `COLUMNS=250` contains contiguously each of `Maximum number of governing articles to return (default: 4, including linked decisions)` (orient), `Maximum number of articles to return (default: 3, including linked decisions)` (context), and `Maximum number of governing articles to return in orient() simulation (default: 4, including linked decisions)` (stats), and SHALL assert the orient and context strings appear contiguously in the `brain79_orient` and `brain79_context` docstrings.
- **C-26**: THE superseded tests `test_defect_1_adr_expansion_counts_inside_effective_max`, `test_ac_b3_orient_returns_bounded_signal1_articles`, `test_4_empty_extraction_fallback`, and `test_5_empty_wiki` SHALL assert respectively: at `max_articles=4` four matching features surface within the cap and their linked ADR appears only at `max_articles=8`; seven signal-1 features plus two linked ADRs surface at most 4 ranked articles at `max_articles=4` in both explicit-path and dirty-discovery calls while drift alerts still render and the oversized-manifest part still inlines the first article and manifests the second; `test_4_empty_extraction_fallback` SHALL assert the C-16 fallback English strings; `test_5_empty_wiki` SHALL assert the C-15 exact return. THE test `test_orient_total_chars_respects_budget_with_manifest_overflow` SHALL call `orient` with `max_articles=40` and still assert the manifest appears with total length at most `64000`.
- **C-27**: WHEN any `.brain-79/` change lands, THE change SHALL go only through `brain79_session_commit`, integrated in the owning `##` section with `last_updated` refreshed, confined to `features/transitive-drift-and-ripple-guards.md` (H1 title phrase, overview gate list, pillar 5), one overview clause in `features/hot-path-performance.md`, and the new `decisions/adr-027-bounded-retrieval-hard-caps.md`; THE coordinator SHALL record outcome, articles, and paths in `.squad/<SLUG>/state.md` before the git commit and the new SHA after.
- **C-28**: THE article `decisions/adr-027-bounded-retrieval-hard-caps.md` SHALL be a `type: decision` article with `related` naming `adr-010` and `adr-024`, SHALL declare no `applies_to`, and SHALL state that ADR-010 signal-1 unboundedness, its flat-`50.0` signal 3, and any ADR-024 tail-budget reading above `64000` are superseded by C-2/C-7/C-10 while their remaining clauses stand.
- **C-29**: WHEN diffed from `f676b18106a9442564d3a7ce6f956441660a0022`, paths SHALL be confined to `src/brain79/core/context.py`, `src/brain79/core/orient.py`, `src/brain79/cli/dispatch.py`, `src/brain79/server.py`, `tests/test_bounded_retrieval.py`, superseded-assertion edits (including the two C-26 function renames) in `tests/test_context.py`, `tests/test_phase2_adversarial.py`, `tests/test_transitive_drift_and_ripple.py`, `tests/test_phase19_hierarchical_index.py`, and the C-34 functions (`test_colon_migration_is_synthesis_preserving`, `test_candidate_diff_confinement`, `_confinement_violations`) in `tests/test_product_governance_mechanisms.py`, `smoke.sh` additive NEW-tagged blocks and the C-35 repairs only, spec/evidence, and `.brain-79/` paths via `session_commit` incl. lock/indexes.
- **C-30**: WHEN the same diff is taken, THE diff SHALL be empty for `specs/2026-12-opencode-mcp-harness.md`, `specs/TEMPLATE.md`, other `specs/` files outside this spec/evidence, `specs/archive/`, `pyproject.toml`, `CHANGELOG.md`, and unlisted `src/brain79/` modules.
- **C-31**: WHEN the frozen battery runs at the candidate, THE exits SHALL be 0 for `lint --strict` (0 errors, 0 warnings), `ci-check --enforcement strict`, specs governance, golden blueprint, release-docs, public-readiness, and full `uv run pytest -q` with non-decreasing totals versus the coordinator G-1 baseline (full-suite totals captured at base `f676b18106a9442564d3a7ce6f956441660a0022` in `.squad/<SLUG>/state.md` before implementation) and skipped delta at most 0.
- **C-32**: THE script `scripts/check_test_totals.sh` no-argument mode SHALL exit 0 under existing thresholds `total >= 1048`, `skipped <= 20`, `failed/errors/xfailed/xpassed = 0`.
- **C-33**: WHEN the validator runs on this spec, the E3 spec, the E2 spec, `specs/2026-12-spec-contract-reconciliation.md`, and `specs/2026-12-phase-20-pypi-distribution.md`, THE exit SHALL be 0 each; the legacy opencode spec is excluded by name under C-30 with debt recorded in the dossier.
- **C-34**: THE superseded tests in `tests/test_product_governance_mechanisms.py` SHALL admit exactly the E4 changes: in `test_colon_migration_is_synthesis_preserving`, admitted additions/extensions SHALL cover exactly the six candidate `features/transitive-drift-and-ripple-guards.md` lines changed under C-27 relative to `f676b18106a9442564d3a7ce6f956441660a0022` (H1 title, overview sentence, pillar-5 heading, three pillar-5 bullets) with existing E3 admissions unchanged; in `_confinement_violations` (called by `test_candidate_diff_confinement`), the allowlist SHALL add exactly the C-29 E4 paths and protected exclusions SHALL add this spec and its evidence; THE E4 `test_candidate_diff_confinement` allowlist SHALL likewise admit `tests/test_product_governance_mechanisms.py`; no other E3 assertion SHALL change.
- **C-35**: THE smoke checks `NEW S1@e1-spec-contract AC-10`, `NEW S3@e2--scars--roadmap AC-10`, and `NEW S3@e2--scars--roadmap AC-11` SHALL be re-anchored to base `f676b18106a9442564d3a7ce6f956441660a0022` with tags and descriptions verbatim: protected diffs SHALL be the union of the C-30 surfaces and the check-specific paths (`AGENTS.md`, `CLAUDE.md`, `.brain-79/SCHEMA.md`, `src/brain79/templates/SCHEMA_GENERAL.md`, `specs/2026-12-phase-20-pypi-distribution.md`) with exclusions only for this spec/evidence and the four C-29 src paths (`src/brain79/core/context.py`, `src/brain79/core/orient.py`, `src/brain79/cli/dispatch.py`, `src/brain79/server.py`), the AC-11 allowlist vs `f676b18` SHALL add exactly the C-29 E4 paths not already allowed, and its includes-file condition SHALL grep `src/brain79/core/lint_organizational.py` in a separate diff vs `8c700afcce240ba613eb79d02b99f7c5b15b1255`; every other `smoke.sh` line SHALL stay byte-identical to `f676b18` except additive E4 blocks.

## Execution slices

| Stage | Scope | AC coverage | Depends on |
|---|---|---|---|
| S1 | Hard caps, primary ordering, weighted deduplicated expansion, context English/monotonic output | AC-1, AC-2, AC-3 | - |
| S2 | Exact orient budget producers and sinks (inline/manifest/anchor/unread tail) | AC-4 | S1 |
| S3 | 13-task-plus-X regression set, superseded assertions, help text, wiki manuals and ADR-027 | AC-5, AC-6, AC-7 | S2 |
| S4 | Frozen battery, confinement, and validator proof | AC-8 | S3 |

## Acceptance criteria (Given / When / Then)

### AC-1: caps bound total rank output at 1/2/4/8 [REG]
- **Verifies**: C-1, C-2, C-5, C-9, C-17, C-18, C-19
- **Method**: test
- **Test ref**: tests/test_bounded_retrieval.py::test_retrieval_caps_bound_total_at_1_2_4_8; Hostile: cap-bypass
### AC-2: expansion is weighted, ceilinged, deduplicated, and never above signal 1
- **Verifies**: C-6, C-7, C-8, C-9, C-22
- **Method**: test
- **Test ref**: tests/test_bounded_retrieval.py::test_expansion_weighting_formula_and_ceiling, tests/test_bounded_retrieval.py::test_expansion_deduplicates_against_primaries, tests/test_bounded_retrieval.py::test_expansion_never_outranks_signal1_primary; Hostile: hub-displacement
### AC-3: context text is English, monotonic, and count-consistent
- **Verifies**: C-4, C-15, C-16, C-23
- **Method**: test
- **Test ref**: tests/test_bounded_retrieval.py::test_context_text_english_monotonic_and_count_matches_rank, tests/test_bounded_retrieval.py::test_context_fallback_and_empty_wiki_english; Hostile: locale-leak
### AC-4: orient never exceeds 64000 with exact tail accounting
- **Verifies**: C-3, C-10, C-11, C-12, C-13, C-14, C-19, C-24
- **Method**: test
- **Test ref**: tests/test_bounded_retrieval.py::test_orient_regression_budget_never_exceeds_64000, tests/test_bounded_retrieval.py::test_orient_budget_manifest_and_surfaced_counts_on_large_fixture; Hostile: tail-overflow
### AC-5: path governors stay in the first two results [REG]
- **Verifies**: C-17, C-18, C-20
- **Method**: test
- **Test ref**: tests/test_bounded_retrieval.py::test_retrieval_regression_governors_in_first_two_on_path_queries; Hostile: governor-displacement
### AC-6: keyword governors survive and unscoped orient stays lean
- **Verifies**: C-17, C-18, C-21
- **Method**: test
- **Test ref**: tests/test_bounded_retrieval.py::test_retrieval_regression_keyword_governors_present, tests/test_bounded_retrieval.py::test_orient_without_task_stays_lean_on_repository_wiki; Hostile: keyword-evasion
### AC-7: help text, superseded assertions, wiki manuals, and ADR-027 land confined
- **Verifies**: C-25, C-26, C-27, C-28
- **Method**: test
- **Test ref**: tests/test_bounded_retrieval.py::test_retrieval_help_text_states_hard_cap; superseded tests in AC-7 scope; Hostile: scope-creep
### AC-8: battery, confinement, and validator scope stay green
- **Verifies**: C-29, C-30, C-31, C-32, C-33, C-34, C-35
- **Method**: test
- **Test ref**: tests/test_bounded_retrieval.py::test_candidate_diff_confinement, tests/test_product_governance_mechanisms.py::test_colon_migration_is_synthesis_preserving, tests/test_product_governance_mechanisms.py::test_candidate_diff_confinement, smoke.sh checks `NEW S1@e1-spec-contract AC-10`, `NEW S3@e2--scars--roadmap AC-10`, `NEW S3@e2--scars--roadmap AC-11`; ci battery in verification_commands; Hostile: scope-creep
