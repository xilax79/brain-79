---
spec_schema: 2
spec_id: SPEC-202612-content-synchronization
title: Synchronize root docs, governance, changelogs, manuals, and ADR metadata with measured reality
kind: feature
status: in_progress
owner: xilax79
last_updated: 2026-12-22
dossier: specs/evidence/2026-12-content-synchronization/dossier.md
depends_on: [SPEC-202612-bounded-retrieval, SPEC-202612-product-governance-mechanisms, SPEC-202612-scar-eradication-roadmap-compaction, SPEC-202612-spec-contract-reconciliation]
superseded_by:
context_refs:
  - docs/wiki-quality-plan-implementation.md
  - docs/wiki-quality-audit-2026-12.md
  - .brain-79/architecture/current-state.md
  - .brain-79/architecture/roadmap-industrial-scale.md
  - .brain-79/features/hot-path-performance.md
  - .brain-79/features/version-governance.md
  - src/brain79/cli/dispatch.py
  - src/brain79/core/doctor.py
verification_commands:
  - uv run brain79 lint --strict
  - uv run brain79 ci-check --enforcement strict
  - uv run pytest -q tests/test_content_synchronization.py
  - uv run pytest -q tests/test_specs_governance.py
  - uv run pytest -q tests/test_transitive_drift_and_ripple.py::test_golden_wiki_blueprint_verification
  - uv run pytest -q tests/test_version_governance.py tests/test_phase11_release_docs.py tests/test_public_readiness.py tests/test_handoff_removal.py
  - uv run pytest -q
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-content-synchronization.md --specs-root specs
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-bounded-retrieval.md --specs-root specs
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-product-governance-mechanisms.md --specs-root specs
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-scar-eradication-roadmap-compaction.md --specs-root specs
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-spec-contract-reconciliation.md --specs-root specs
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-phase-20-pypi-distribution.md --specs-root specs
  - bash scripts/check_test_totals.sh
  - bash smoke.sh
adversarial:
  status: passed
  reviewer: pi/opencode-go/deepseek-v4.1-flash@high; pi/opencode-go/subq-savant-1.4-free@high
  rounds: 5
frozen_sha256: a690031a388c1bfec801f4256f1564768a82ee0ac6700c898c2ba0871b0e1028
---

# Synchronize root docs, governance, changelogs, manuals, and ADR metadata with measured reality

## Invariants and non-goals

- E6 process rules, product mechanisms, and retrieval behavior stay out of scope; no product code changes except tests this spec names.
- No `schema_version`, package-version, `main`, or push change; rollback is a plain revert of the stage merge.
- Class-1 ADR bodies stay append-only: supersession edits touch frontmatter and the `## Status` section only.
- Wiki historical articles stay byte-identical; ADR bodies stay byte-identical outside `## Status`; root `CHANGELOG.md` version sections are replaced by the C-8 pointer (the one pinned exception to root-prose preservation).
- Wiki edits go through `session_commit` only; direct `.brain-79/` file edits are forbidden.

## Behavioral contract

- **C-1**: THE CLI count stated in `ARCHITECTURE.md`, `USER_GUIDE.md`, and living wiki manuals SHALL be 23 public subcommands plus the hidden `merge-drift-lock` driver (24 `WHITELIST` entries in `src/brain79/cli/dispatch.py`), and THE MCP count SHALL be 9 (`MCP_TOOLS` in `src/brain79/server.py`); THE roadmap Phase-17 row (`27 CLI commands` at v0.18.0) and ADR-023 body are pinned historical exceptions outside the living-count scan.
- **C-2**: THE doctor count stated in root docs and manuals SHALL be 9 checks, matching the live `uv run brain79 doctor --format json` check list, the `run_doctor` docstring, and the dispatch help text.
- **C-3**: THE primary drift store named in root docs SHALL be the git-tracked `.brain-79/drift.lock`; `.drift_manifest.json` SHALL NOT be presented as the primary store anywhere in `ARCHITECTURE.md` or `USER_GUIDE.md` and MAY be named only as a legacy derived cache.
- **C-4**: THE root docs SHALL describe hierarchical bounded indexes (root `INDEX.md`, per-section `INDEX.md`, deterministic shards) and SHALL NOT prescribe the flat single-index layout or the Spanish backlink form.
- **C-5**: THE `ARCHITECTURE.md` module map SHALL name every live `src/brain79/**/*.py` module (51 at freeze, by full relative path) exactly once, sourced from a live `find src/brain79 -name '*.py'` listing recorded in the dossier.
- **C-6**: THE raw strings `Volver al Índice`, `7-point`, and `28-file module architecture` SHALL each occur 0 times in `ARCHITECTURE.md` and `USER_GUIDE.md` at candidate (no exceptions; `.drift_manifest.json` is governed by C-3).
- **C-7**: THE governing articles SHALL be `features/project-upgrade-and-multi-harness-doctor.md` for all 6 `src/brain79/templates/*.md` files (including normative `SCHEMA.md`) and `architecture/current-state.md` for `llms.txt`; both target sets SHALL appear in `.brain-79/drift.lock` after a `session_commit` restamp, and editing a template SHALL drift its governing article.
- **C-8**: THE canonical changelog SHALL be the wiki `.brain-79/changelog/`; root `CHANGELOG.md` SHALL be reduced to a pointer of at most 40 lines naming `.brain-79/changelog/INDEX.md`, stating that unreleased notes become a wiki changelog article at release, with no duplicated version sections.
- **C-9**: WHEN the changelog merge completes, THE set of versions in pre-change root `CHANGELOG.md` headers (24 at freeze, from `git show` at the stage base) SHALL be covered by wiki changelog articles, with `legacy-internal-releases.md` covering 1.0.0, 1.1.0, 2.0.0, and 2.0.2 as one pinned consolidated exception.
- **C-10**: THE active-version entry SHALL mean the wiki changelog article whose frontmatter `version:` equals the package `__version__` (0.23.0 at freeze); governance tests SHALL assert exactly one canonical changelog and that entry.
- **C-11**: THE `content_hash_cache` capability SHALL have canonical prose with real signatures (`cache_path_for(wiki_root)`, `load_entries(wiki_root)`, `store_entries(wiki_root, entries)`) in `features/transitive-drift-and-ripple-guards.md`, its sole `applies_to` owner at freeze.
- **C-12**: THE prefix-bucket `WorkspaceIndex` capability SHALL have canonical prose rendering `WorkspaceIndex(project_root, wiki_root, all_paths, known_dirs, known_wiki_prefixes, ...)` and naming the prefix-bucket candidate restriction in `features/transitive-drift-and-ripple-guards.md` (owner of `src/brain79/core/drift.py`).
- **C-13**: THE diff-scoped `ci-check` capability SHALL have canonical prose rendering `run_ci_check(project_root, wiki_root, *, base_ref, ...)` and naming diff-scoped drift evaluation in `features/lifecycle-hooks-and-ci-gate.md` (owner of `src/brain79/core/ci_check.py`).
- **C-14**: THE single-pass lint snapshot capability SHALL have canonical prose rendering `collect_wiki_lint_results(wiki_root=None, *, workspace_index=None)` in `features/organizational-enforcement.md` (owner of `src/brain79/core/lint.py`).
- **C-15**: THE `BoundedFifoDict` capability SHALL have canonical prose rendering `BoundedFifoDict(max_entries)` with FIFO eviction semantics in `features/cross-platform-and-lock-isolation.md` (owner of `src/brain79/core/locks.py`).
- **C-16**: THE FTS5 exception SHALL be verified, not rewritten: `features/hot-path-performance.md` already documents the FTS5 index, and E5 SHALL NOT duplicate it into another manual.
- **C-17**: THE signature floor SHALL be at least 50% by this pinned method: sample every public top-level function (125 at freeze) in the ten named top modules (`context`, `session_commit`, `lint_organizational`, `frontmatter`, `drift`, `orient`, `wiki`, `validation`, `navigation`, `server`); owners are all live `applies_to` articles under `.brain-79/{features,architecture,product,topics}`; a function counts documented iff an owning manual contains its name followed by `(` with its first parameter name (first positional, else first keyword-only) within 400 characters of the name start, and a zero-parameter function counts iff its name followed by `(` occurs in an owning manual; THE test SHALL implement exactly the verbatim measurement script recorded in the dossier.
- **C-18**: THE baseline for C-17 at freeze SHALL be 14 of 125 (11.2%) by the C-17 method, recorded verbatim in the dossier; THE candidate SHALL reach at least 63 of 125 (50%).
- **C-19**: THE symbols `MAX_ARTICLE_BYTES` (with 20480 or 20_480 within 200 chars), `MAX_ORIENT_INLINE_CHARS` (with 64000 or 64_000 within 200 chars), `rank_context_articles` (`(` plus first parameter `task` within 400 chars), `commit_session` (`(` plus first parameter `payload` within 400 chars), `BoundedFifoDict` (C-15 rendering), and `content_hash_cache` (C-11 signatures) SHALL each satisfy that rule in an owning manual.
- **C-20**: THE supersession pairs (017→013, 020→001, 023→012, 024→008) SHALL each be verified from the articles' own prose in the dossier table before any frontmatter is written; THE successor SHALL carry `supersedes:` and THE replaced article SHALL carry a scoped `## Status` note naming the successor and SHALL NOT carry a `superseded_by:` key (outside the validator-closed decision key set).
- **C-21**: IF a pair's prose replaces only enumerated clauses, THE replaced ADR SHALL keep `status: accepted` with a scoped-supersession Status note (the E1 ADR-019/026 precedent); IF a pair replaces the whole decision, THE replaced ADR SHALL receive `status: superseded`. THE dossier table SHALL state which branch each pair takes and why; all four pairs take the scoped branch at freeze.
- **C-22**: THE new ADR-028 SHALL define `feature.version` as the version of the last material contract change, refreshed in the same commit as a material body change, and SHALL state what lint can enforce (semver format, version not exceeding the package version) and cannot (materiality judgment).
- **C-23**: THE corpus application SHALL set every feature manual whose body (beyond frontmatter) differs from the stage base to `version: 0.23.0` with `last_updated` equal to the git commit date (`%cs`) of the last commit touching that file, and SHALL NOT leave any feature `version` greater than the package version 0.23.0.
- **C-24**: THE roadmap latency figure `3.076829` SHALL occur 0 times in `architecture/roadmap-industrial-scale.md`; any latency figure retained SHALL equal the recorded benchmark artifact value 3.059839 (`phase22-scale/results.json`) cited in the same bullet.
- **C-25**: THE candidate SHALL add 0 distillation scars, preserve sentence case, and pass `lint --strict` and `ci-check --enforcement strict` with exit 0.
- **C-26**: THE governance tests `tests/test_version_governance.py::test_root_changelog_entry_parity`, `tests/test_phase11_release_docs.py`, and `tests/test_handoff_removal.py` root-changelog assertions SHALL be updated to the C-8 pointer contract and wiki-canonical assertions in the same commits as the pointer reduction.
- **C-27**: THE candidate diff against the stage base SHALL touch only: `ARCHITECTURE.md`, `USER_GUIDE.md`, `llms.txt`, `CHANGELOG.md`, `.brain-79/**` (via `session_commit`), `tests/test_content_synchronization.py` (new), `tests/test_version_governance.py`, `tests/test_phase11_release_docs.py`, `tests/test_handoff_removal.py`, `tests/test_bounded_retrieval.py` and `tests/test_product_governance_mechanisms.py` (confinement/colon-migration re-anchoring to admit E5 only, mirroring E4 Amendment 2, all other frozen assertions unchanged), `smoke.sh` (including re-anchoring foreign E1–E4 confinement checks to admit E5), and `specs/**` for this spec; product code under `src/brain79/**/*.py`, `pyproject.toml`, and `main` SHALL stay untouched.
- **C-28**: THE `smoke.sh` deliverable SHALL add three feature-namespaced checks (`NEW S1@e5-content-sync AC-1`, `NEW S2@e5-content-sync AC-7`, `NEW S3@e5-content-sync AC-9`) that PASS on the candidate and FAIL when run against the stage base tree.

## Execution slices

| Stage | Scope | AC coverage | Depends on |
|---|---|---|---|
| S1 | Root docs sync, templates/llms governance, canonical changelog merge | AC-1, AC-2, AC-3, AC-4 | - |
| S2 | Phase-22 canonical prose and signature depth floor | AC-5, AC-6, AC-7 | S1 |
| S3 | Supersession metadata, single CLI count, ADR-028 version semantics, metadata refresh | AC-8, AC-9, AC-10 | S2 |
| S4 | Frozen battery, confinement, and validator proof on the final candidate | AC-11 | S3 |

## Acceptance criteria (Given / When / Then)

### AC-1: root docs state measured counts, drift store, and hierarchical indexes

- **Verifies**: C-1, C-2, C-3, C-4
- **Method**: test
- **Test ref**: tests/test_content_synchronization.py::test_root_docs_match_live_counts_and_module_map; Hostile: stale-count

### AC-2: module map is complete and legacy strings are absent from root docs

- **Verifies**: C-5, C-6
- **Method**: test
- **Test ref**: tests/test_content_synchronization.py::test_root_docs_match_live_counts_and_module_map, tests/test_content_synchronization.py::test_legacy_strings_absent_from_root_docs; Hostile: stale-count

### AC-3: templates and llms.txt are governed by named articles and editing one drifts

- **Verifies**: C-7
- **Method**: test
- **Test ref**: tests/test_content_synchronization.py::test_templates_and_llms_governed_in_drift_lock, tests/test_content_synchronization.py::test_template_edit_drifts_governing_article; Hostile: ungoverned-template

### AC-4: exactly one canonical changelog with lossless coverage and updated governance tests

- **Verifies**: C-8, C-9, C-10, C-26
- **Method**: test
- **Test ref**: tests/test_content_synchronization.py::test_single_canonical_changelog_and_version_coverage, tests/test_version_governance.py::test_root_changelog_entry_parity; Hostile: changelog-loss

### AC-5: content-hash, WorkspaceIndex, and ci-check capabilities documented with real signatures

- **Verifies**: C-11, C-12, C-13
- **Method**: test
- **Test ref**: tests/test_content_synchronization.py::test_phase22a_capabilities_documented_in_owning_manuals; Hostile: missing-signature

### AC-6: lint snapshot and BoundedFifoDict documented; FTS5 not duplicated

- **Verifies**: C-14, C-15, C-16
- **Method**: test
- **Test ref**: tests/test_content_synchronization.py::test_phase22b_capabilities_documented_in_owning_manuals; Hostile: missing-signature

### AC-7: sampled signature coverage reaches the floor and named symbols are documented

- **Verifies**: C-17, C-18, C-19
- **Method**: test
- **Test ref**: tests/test_content_synchronization.py::test_signature_sample_coverage_floor, tests/test_content_synchronization.py::test_named_constants_documented_in_owning_manuals; Hostile: signature-gaming

### AC-8: supersession metadata is evidence-verified and confined to frontmatter plus Status

- **Verifies**: C-20, C-21
- **Method**: test
- **Test ref**: tests/test_content_synchronization.py::test_supersession_metadata_matches_dossier_table; Hostile: body-mutation

### AC-9: feature.version semantics are decided and applied corpus-wide

- **Verifies**: C-22, C-23
- **Method**: test
- **Test ref**: tests/test_content_synchronization.py::test_feature_version_semantics_applied; Hostile: version-inflation

### AC-10: one CLI count in living docs and the roadmap latency figure is corrected

- **Verifies**: C-1, C-24
- **Method**: test
- **Test ref**: tests/test_content_synchronization.py::test_single_cli_count_in_living_docs, tests/test_content_synchronization.py::test_roadmap_latency_matches_benchmark_artifact; Hostile: count-drift

### AC-11: final candidate is green, scar-free, confined, and smoke-proven

- **Verifies**: C-25, C-27, C-28
- **Method**: test
- **Test ref**: tests/test_content_synchronization.py::test_candidate_diff_confinement, smoke.sh checks `NEW S1@e5-content-sync AC-1`, `NEW S2@e5-content-sync AC-7`, `NEW S3@e5-content-sync AC-9`; ci battery in verification_commands; Hostile: scope-creep
