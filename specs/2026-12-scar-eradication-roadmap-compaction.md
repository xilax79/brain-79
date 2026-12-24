---
spec_schema: 2
spec_id: SPEC-202612-scar-eradication-roadmap-compaction
title: Eradicate distillation scars and compact the roadmap
kind: refactor
status: in_progress
owner: xilax79
last_updated: 2026-12-21
dossier: specs/evidence/2026-12-scar-eradication-roadmap-compaction/dossier.md
depends_on: [SPEC-202612-spec-contract-reconciliation]
superseded_by:
context_refs:
  - docs/wiki-quality-plan-implementation.md
  - docs/wiki-quality-audit-2026-12.md
  - .brain-79/decisions/adr-026-spec79-schema-2-contract.md
  - .brain-79/decisions/adr-019-external-specs-and-requirements-standard.md
  - .brain-79/architecture/roadmap-industrial-scale.md
  - src/brain79/core/lint_organizational.py
  - src/brain79/core/validation.py
  - tests/test_temporal_decontamination.py
verification_commands:
  - uv run brain79 lint --strict
  - uv run brain79 ci-check --enforcement strict
  - uv run pytest -q tests/test_distillation_scar_lint.py
  - uv run pytest -q tests/test_specs_governance.py
  - uv run pytest -q tests/test_transitive_drift_and_ripple.py::test_golden_wiki_blueprint_verification
  - uv run pytest -q tests/test_phase11_release_docs.py tests/test_public_readiness.py
  - uv run pytest -q
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-scar-eradication-roadmap-compaction.md --specs-root specs
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-phase-20-pypi-distribution.md --specs-root specs
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-spec-contract-reconciliation.md --specs-root specs
  - bash scripts/check_test_totals.sh
adversarial:
  status: passed
  reviewer: pi/opencode-go/deepseek-v4.1-flash@high; pi/opencode-go/subq-savant-1.4-free@high
  rounds: 5
frozen_sha256: 06cd813aef2507a8cc59805e4740084ce3967f1a29ac61432d15081446dce4c1
---

# Eradicate distillation scars and compact the roadmap

## Invariants and non-goals

- Guard C presence, the ADR `applies_to` prohibition, coverage excludes, doctor parity, retrieval bounds, and root-docs sync stay out of scope; stages E3, E4, and E5 own them.
- No change to the wiki on-disk format, `.brain-79/SCHEMA.md`, `schema_version`, any package version, or `main`; nothing is pushed; rollback is a plain revert of the stage merge before first publication.
- Every existing specification file except this one stays byte-identical, including the frozen legacy `specs/2026-12-opencode-mcp-harness.md` whose validator debt is recorded by name in the dossier.
- This specification stays `in_progress` after its squad run; closure is deferred to the final user UAT in stage E6.

## Behavioral contract

- **C-1**: THE canonical scar pattern SHALL be the case-insensitive regular expression `^\s*(?:[-*+]\s*)?(SPEC-[0-9A-Za-z][0-9A-Za-z-]*\b[^.\n]{0,120}\b(?:stage|distillation|closure|fix|refinement|shipped|release|s\d|q-\d|phase\s+\d+)\b|Phase\s+\d+(?:\.\d+)?\b[^.\n]{0,120}\b(?:closure|fix|distillation|stage|s\d)\b|fix-s\d|release mechanics\b)|\bdigests?\s+(?:are\s+)?restamped\b|\brestamped by\b|added public symbol '|changed public signature for '|has unresolved drift targeting` applied per body line.
- **C-2**: WHEN lint scans, THE scan SHALL skip heading lines (stripped line starting with `#`), code-fence contents, `INDEX*.md` files, `SCHEMA.md`, and paths under `_raw/` or `handoffs/`, and SHALL skip inactive articles (status or stability in `INACTIVE_STATUSES`, the closed set `superseded`, `deprecated`, `rejected`, `archived`, `legacy`).
- **C-3**: THE function `check_append_only_distillation_scar` in `src/brain79/core/lint_organizational.py` SHALL return one `OrganizationalIssue` per matching line with rule `append_only_distillation_scar`, severity `error`, the article path, and the line number, scanning only articles under `product/`, `architecture/`, `features/`, and `decisions/`; `topics/` is outside lint scope and roadmaps are not exempt.
- **C-4**: WHEN `lint_organizational()` runs, THE issue list SHALL include the C-3 issues, so `brain79 lint --strict` on a scarred fixture wiki exits nonzero with the issue reported as an error.
- **C-5**: WHEN a body line mentions a `SPEC-` id only mid-line and that mention is the line's only scar signal (no anchored C-1 match and no echo or restamp substring anywhere on the line), THE C-3 function SHALL NOT report that line; a line independently matching an anchored `Phase`, `fix-s`, or `release mechanics` branch SHALL still report under C-3.
- **C-6**: THE test `test_scar_fixture_fails_lint_strict` SHALL assert that a fixture article under `features/` containing one anchored scar line produces a C-3 error issue naming that path and line.
- **C-7**: THE test `test_scar_clean_synthesis_passes` SHALL assert that a fixture article whose body integrates the same fact in evergreen prose with a mid-line `SPEC-` mention produces no C-3 issue.
- **C-8**: THE test `test_scar_inside_code_fence_passes` SHALL assert that scar-pattern text inside a fenced code block produces no C-3 issue.
- **C-9**: WHEN `validate_article_content` validates a non-index article under `product/`, `architecture/`, `features/`, `decisions/`, or `topics/` that is not inactive, THE body SHALL be rejected with rule `distillation_scar_echo` if any code-fence-masked body line contains `added public symbol '`, `changed public signature for '`, or `has unresolved drift targeting`.
- **C-10**: THE rejection in C-9 SHALL be reachable through `commit_session` and through `write_article`, because both paths call `validate_article_content` before any disk mutation.
- **C-11**: THE test `test_echo_write_rejected_for_each_diagnostic_substring` SHALL assert rejection for each of the three C-9 substrings and acceptance of the same article with the substring replaced by evergreen prose.
- **C-12**: WHEN the C-1 pattern (with C-2 exclusions, `INDEX*.md` excluded) runs over `.brain-79/{product,architecture,features,decisions,topics}/*.md` at base commit `f4ab5f6aacb3b30b3cbf4094d8b58c9d25736f70`, THE count SHALL be 77 lines in 19 articles.
- **C-13**: WHEN the C-1 pattern runs over the same directories at the candidate commit, THE count SHALL be 0 lines.
- **C-14**: THE test `test_repository_wiki_has_no_distillation_scars` SHALL assert the C-13 count of 0 over the repository `.brain-79/` tree.
- **C-15**: WHEN a scar at the base is purged, THE substantive fact SHALL be integrated into the owning `##` section of the same article in evergreen prose and the process note SHALL be deleted; a scar carrying only process content (restamp, closure marker, digest note) SHALL be deleted outright with no replacement sentence.
- **C-16**: THE scarred articles at the base SHALL be exactly these 6 of the 19: `product/overview.md`; `architecture/current-state.md`, `architecture/dispatcher.md`, `architecture/mcp-server.md`, `architecture/roadmap-industrial-scale.md`, `architecture/symmetry.md`.
- **C-17**: THE remaining scarred articles at the base SHALL be exactly these 13: `features/cli.md`, `features/cross-platform-and-lock-isolation.md`, `features/mcp-server.md`, `features/organizational-enforcement.md`, `features/project-upgrade-and-multi-harness-doctor.md`, `features/session-triage-and-research-persistence.md`, `features/team-collaboration-and-onboarding.md`, `features/transitive-drift-and-ripple-guards.md`, `features/version-governance.md`, `decisions/adr-010-orient-and-3-signal-context-ranking.md`, `decisions/adr-011-session-commit-and-batch-reading.md`, `decisions/adr-012-structural-quality-and-drift-detection.md`, `decisions/adr-013-versioning-and-release-governance.md`.
- **C-18**: THE heading `## Evolution note — SPEC-021 empty-section sentinel (v0.21.0)` in `.brain-79/decisions/adr-023-external-drift-lockfile.md` SHALL be replaced by the evergreen heading `## Evolution note — empty-section sentinel` with its body unchanged.
- **C-19**: WHEN the ripple gate or Guard C demands an umbrella edit caused by this stage, THE edit SHALL be confined to one or more clauses or sentences inside the owning `##` section of the demanded article plus its `last_updated`, written in the same `brain79_session_commit` call as the change that demands it; any article under the five C-13 directories may receive such a confined edit.
- **C-20**: WHEN any `.brain-79/` change lands, THE change SHALL be written only through `brain79_session_commit`, integrated inside the owning `##` section, with `last_updated` refreshed in the same commit, and THE squad coordinator SHALL record the session-commit outcome, the articles written, and the changed paths in `.squad/<SLUG>/state.md` before the git commit lands and the new commit SHA immediately after.
- **C-21**: THE file `.brain-79/architecture/roadmap-industrial-scale.md` SHALL measure strictly under 17400 bytes at the candidate commit, down from 20389 bytes at the C-12 base.
- **C-22**: THE `applies_to` list of `.brain-79/architecture/roadmap-industrial-scale.md` SHALL equal exactly [`docs/wiki-quality-plan-implementation.md`]: no entry under `.brain-79/features/`, the exact string `.brain-79/features/*.md` absent from the list, and the list non-empty so no `unanchored_governance_article` warning fires.
- **C-23**: THE roadmap SHALL NOT contain the H2 headings for phases 19, 21, and 22 (`## Phase 19`, `## Phase 21`, `## Phase 22` prefixes absent); closed-phase history SHALL be carried only by the compact completed-foundation pointer table and by links to `changelog/` articles, while the phase 20 and phase 23 sections and the deferred backlog SHALL remain; THE completed-foundation pointer table SHALL gain one row citing `v0.21.0` and one row citing `v0.22.0`, each linking to its `changelog/` article, and the milestone diagram and priority-order rows for phases 19, 21, and 22 MAY remain as compact status rows.
- **C-24**: THE test `test_roadmap_applies_to_has_no_feature_wildcard` SHALL assert C-22 against the repository roadmap frontmatter.
- **C-25**: THE test `test_roadmap_not_rippled_by_feature_edit` SHALL assert that, in a fixture wiki whose roadmap article carries the post-C-22 `applies_to` set, editing a `features/` article does not ripple the roadmap article, and THE test `test_roadmap_below_byte_budget` SHALL assert C-21 against the repository roadmap bytes.
- **C-26**: WHEN the candidate diff is compared with the C-12 base, THE changed paths SHALL be confined to `src/brain79/core/lint_organizational.py`, `src/brain79/core/validation.py`, `tests/test_distillation_scar_lint.py`, `smoke.sh` confined to additive NEW-tagged inventory blocks plus exactly two repairs (the `s21_ac7` REG block reading the expected version dynamically from `src/brain79/__init__.py`, and the `s1_ac10` block re-anchored to the C-12 base with protected list C-27 plus `AGENTS.md`, `CLAUDE.md`, and `specs/2026-12-phase-20-pypi-distribution.md`), every other pre-existing `smoke.sh` line byte-identical to the C-12 base, this specification and its evidence directory, and `.brain-79/` paths under the five C-13 directories plus `drift.lock` and index files updated by `brain79_session_commit`.
- **C-27**: WHEN the candidate diff is compared with the C-12 base, THE diff SHALL be empty for `specs/2026-12-opencode-mcp-harness.md`, `specs/TEMPLATE.md`, every file under `specs/archive/`, `pyproject.toml`, `.brain-79/SCHEMA.md`, and `CHANGELOG.md`.
- **C-28**: WHEN the spec79 validator runs over this specification, over `specs/2026-12-phase-20-pypi-distribution.md`, and over `specs/2026-12-spec-contract-reconciliation.md`, THE run SHALL exit 0 for each; `specs/2026-12-opencode-mcp-harness.md` is excluded by name under C-27 and its validator debt SHALL be recorded by name in the dossier.
- **C-29**: WHEN the frozen battery runs at the candidate commit, THE run SHALL exit 0 for `brain79 lint --strict` with 0 errors and 0 warnings, for `brain79 ci-check --enforcement strict`, for the specifications governance tests, for the golden blueprint test, for the release-docs tests, for the public-readiness tests, and for the full suite `uv run pytest -q`.
- **C-30**: THE script `scripts/check_test_totals.sh` no-argument mode SHALL exit 0 at the candidate commit under its existing thresholds `total >= 1048`, `skipped <= 20`, `failed = 0`, `errors = 0`, `xfailed = 0`, `xpassed = 0`.
- **C-31**: THE compiled scar pattern used by the C-3 lint function SHALL equal the C-1 expression character for character; THE test `test_canonical_scar_pattern_matches_contract` SHALL assert that equality against the literal C-1 string.
- **C-32**: THE test `test_scar_exclusions_skip_heading_index_and_inactive` SHALL assert no C-3 issue for a scar-shaped heading line, for a scar line inside `features/INDEX.md`, and for a scar line in an article with `status: legacy`.
- **C-33**: THE test `test_base_scar_count_is_77_lines_in_19_articles` SHALL measure the C-1 pattern with C-2 exclusions over the tree at the C-12 base commit and assert 77 lines in exactly the C-16/C-17 article set; WHEN the base commit is unresolvable (shallow checkout), THE test SHALL skip via `pytest.skip` instead of failing.
- **C-34**: THE test `test_adr023_evolution_heading_is_evergreen` SHALL assert that `.brain-79/decisions/adr-023-external-drift-lockfile.md` contains the exact heading `## Evolution note — empty-section sentinel`, does not contain `SPEC-021 empty-section sentinel`, and the sha256 of the entire file content after exactly two normalizations (the exact new heading line replaced by the base heading `## Evolution note — SPEC-021 empty-section sentinel (v0.21.0)`, and the `last_updated:` line value replaced by `NORMALIZED`) equals a sha256 constant recorded in the test, computed with the identical normalizations over the base-tree file.
- **C-35**: THE test `test_roadmap_closed_phase_headings_absent_and_future_sections_present` SHALL assert that `## Phase 19`, `## Phase 21`, and `## Phase 22` heading prefixes are absent from the roadmap, that `## Phase 20`, `## Phase 23`, and `## Deferred backlog` are present, and that inside the completed-foundation table section one table row (a line starting with `|`) contains both `v0.21.0` and `../changelog/v0-21-0.md` and another such row contains both `v0.22.0` and `../changelog/v0-22-0.md`.
- **C-36**: THE six base scars in `.brain-79/architecture/roadmap-industrial-scale.md` SHALL be deleted outright with no replacement sentence in the roadmap; C-36 is the sole exception to C-15 integration and applies to exactly those six lines, whose facts already live in `features/organizational-enforcement.md` and `features/session-triage-and-research-persistence.md` (product umbrella governance), `features/project-upgrade-and-multi-harness-doctor.md` (init-time foundational seeding), and `features/hot-path-performance.md` (`.cache/` enumeration exclusion); C-15 applies unchanged to the other 71 base scar lines.

## Execution slices

| Stage | Scope | AC coverage | Depends on |
|---|---|---|---|
| S1 | Scar lint rule, write-time anti-echo, and their tests in `lint_organizational.py`, `validation.py`, and `tests/test_distillation_scar_lint.py` | AC-1, AC-2, AC-3 | - |
| S2 | Scar purge of the 19 C-16/C-17 articles, the ADR-023 heading rename, and roadmap compaction through `brain79_session_commit` | AC-4, AC-5, AC-6, AC-7, AC-8, AC-9 | S1 |
| S3 | Frozen battery, confinement and frozen-surface proof, validator-clean proof | AC-10, AC-11, AC-12 | S2 |

## Acceptance criteria (Given / When / Then)

### AC-1: scar lint rule flags append-only paragraphs under the canonical pattern
- **Verifies**: C-1, C-3, C-4, C-6, C-31
- **Method**: test
- **Test ref**: tests/test_distillation_scar_lint.py::test_scar_fixture_fails_lint_strict, tests/test_distillation_scar_lint.py::test_canonical_scar_pattern_matches_contract; Hostile: temporal-evasion
### AC-2: clean synthesis, code fences, and exclusions pass the scar rule
- **Verifies**: C-2, C-5, C-7, C-8, C-32
- **Method**: test
- **Test ref**: tests/test_distillation_scar_lint.py::test_scar_clean_synthesis_passes, tests/test_distillation_scar_lint.py::test_scar_inside_code_fence_passes, tests/test_distillation_scar_lint.py::test_scar_exclusions_skip_heading_index_and_inactive; Hostile: false-flag
### AC-3: write-time anti-echo rejects raw diagnostic substrings
- **Verifies**: C-9, C-10, C-11
- **Method**: test
- **Test ref**: tests/test_distillation_scar_lint.py::test_echo_write_rejected_for_each_diagnostic_substring; Hostile: validator-echo
### AC-4: every base scar is purged by synthesis in place, zero remain
- **Verifies**: C-13, C-14, C-15, C-16, C-17, C-36
- **Method**: test
- **Test ref**: tests/test_distillation_scar_lint.py::test_repository_wiki_has_no_distillation_scars; inspection of the 19 purged articles against C-15; Hostile: cosmetic-append
### AC-5: the base tree measures 77 scar lines in the exact 19-article set
- **Verifies**: C-12, C-33
- **Method**: test
- **Test ref**: tests/test_distillation_scar_lint.py::test_base_scar_count_is_77_lines_in_19_articles; Hostile: stale-baseline
### AC-6: ADR-023 evolution heading is evergreen
- **Verifies**: C-18, C-34
- **Method**: test
- **Test ref**: tests/test_distillation_scar_lint.py::test_adr023_evolution_heading_is_evergreen; Hostile: heading-scar
### AC-7: roadmap size and governance set are compact and non-empty
- **Verifies**: C-21, C-22, C-24, C-25
- **Method**: test
- **Test ref**: tests/test_distillation_scar_lint.py::test_roadmap_applies_to_has_no_feature_wildcard, tests/test_distillation_scar_lint.py::test_roadmap_below_byte_budget; Hostile: unanchored-roadmap
### AC-8: roadmap closed-phase sections are replaced by pointers
- **Verifies**: C-23, C-35
- **Method**: test
- **Test ref**: tests/test_distillation_scar_lint.py::test_roadmap_closed_phase_headings_absent_and_future_sections_present; Hostile: closed-phase-bloat
### AC-9: editing a feature article does not ripple the roadmap
- **Verifies**: C-25
- **Method**: test
- **Test ref**: tests/test_distillation_scar_lint.py::test_roadmap_not_rippled_by_feature_edit; Hostile: hub-ripple
### AC-10: confined wiki edits arrive only through the transactional write path
- **Verifies**: C-19, C-20
- **Method**: inspection
- **Test ref**: inspection of the `.squad/<SLUG>/state.md` gate log against the candidate diff; Hostile: scope-creep
### AC-11: candidate diff stays inside the confinement allowlist and frozen paths stay identical
- **Verifies**: C-26, C-27
- **Method**: ci
- **Test ref**: git diff --name-only f4ab5f6aacb3b30b3cbf4094d8b58c9d25736f70; git diff --stat f4ab5f6aacb3b30b3cbf4094d8b58c9d25736f70 -- specs/2026-12-opencode-mcp-harness.md specs/TEMPLATE.md specs/archive pyproject.toml .brain-79/SCHEMA.md CHANGELOG.md; Hostile: silent-edit
### AC-12: validator scope and frozen battery pass on the candidate tree
- **Verifies**: C-28, C-29, C-30
- **Method**: ci
- **Test ref**: uv run brain79 lint --strict; uv run brain79 ci-check --enforcement strict; uv run pytest -q tests/test_specs_governance.py; uv run pytest -q tests/test_transitive_drift_and_ripple.py::test_golden_wiki_blueprint_verification; uv run pytest -q; bash scripts/check_test_totals.sh; bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-scar-eradication-roadmap-compaction.md --specs-root specs; bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-phase-20-pypi-distribution.md --specs-root specs; bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-spec-contract-reconciliation.md --specs-root specs; Hostile: residual-red
