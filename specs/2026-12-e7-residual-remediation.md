---
spec_schema: 2
spec_id: SPEC-202612-e7-residual-remediation
title: Remediate E7 audit residuals R1 through R8
kind: bugfix
status: in_progress
owner: xilax79
last_updated: 2026-12-23
dossier: specs/evidence/2026-12-e7-residual-remediation/dossier.md
depends_on: [SPEC-202612-generator-process-rules]
superseded_by:
context_refs:
  - .brain-79/SCHEMA.md
  - .brain-79/decisions/adr-028-feature-version-semantics.md
  - .brain-79/features/organizational-enforcement.md
  - .brain-79/architecture/defect-backlog.md
  - src/brain79/core/lint.py
  - src/brain79/core/lint_organizational.py
  - src/brain79/core/frontmatter.py
  - src/brain79/core/ci_check.py
  - src/brain79/core/navigation.py
verification_commands:
  - uv run brain79 lint --strict
  - uv run brain79 ci-check --enforcement strict
  - uv run pytest -q tests/test_e7_residual_remediation.py
  - uv run pytest -q
  - bash scripts/check_test_totals.sh
  - bash "$HOME/.agents/skills/spec79/scripts/validate_spec.sh" specs/2026-12-e7-residual-remediation.md --specs-root specs
  - bash "$HOME/.agents/skills/spec79/scripts/validate_spec.sh" specs/2026-12-generator-process-rules.md --specs-root specs
adversarial:
  status: passed
  reviewer: pi/opencode-go/subq-savant-1.4-free@high
  rounds: 5
frozen_sha256: e609b3f79c1f12cb0c491d3a7049a34b5d66c9a43a7e2c92bafdfd50e0fe8810
---

# Remediate E7 audit residuals R1 through R8

## Invariants and non-goals

- Work only on branch `experiment/e7-remediation-hy4` at base `23e6a72`; no merge, no push, no touch of `main` or any other lane's branch, and no change to `pyproject.toml` or package version.
- Wiki edits land only through `brain79_session_commit` with synthesis in place, 0 new distillation scars, and restamped `.brain-79/drift.lock`; root `CHANGELOG.md` pointer stub, historical changelog articles, and roadmap phase rows stay unchanged.
- Golden wiki tests, bounded retrieval caps, E1-E6 confinement tests, and all existing public CLI/MCP signatures stay green; no spec closure occurs in this lane.
- All review passes in this lane use `pi` + `opencode-go/subq-savant-1.4-free` at effort `high` in distinct fresh sessions and worktrees; this roster deviation from cross-model review is recorded in the dossier and squad state.

## Behavioral contract

- **C-1**: THE `collect_wiki_lint_results(wiki_root, ...)` SHALL promote `documentation_drift_suspected` from `info` to `error` severity when and only when `active_schema.enforcement == "strict"`, and SHALL keep it at `info` severity in `balanced` and `advisory` tiers; `check_documentation_drift` SHALL keep emitting `info` so promotion has one owning site.
- **C-2**: THE `brain79 lint --strict` command SHALL exit 1 on that promoted drift error and `brain79 ci-check --enforcement strict` SHALL exit 1 on the same drifted governed file, while a clean governed tree SHALL exit 0 on both surfaces and plain `brain79 lint` without strict flags SHALL exit 0 on drift info.
- **C-3**: THE R1 fixture SHALL be a scratch git wiki with one `type: feature` article whose `applies_to` targets a source file with a `git log -1 --format=%cs` date strictly newer than the article `last_updated`, and SHALL assert equal non-zero exits from `lint --strict` and `ci-check --enforcement strict` plus 0/0 on the clean state.
- **C-4**: THE 28 living ADR articles under `.brain-79/decisions/adr-*.md` SHALL each use the canonical H1 shape `# ADR-NNN — Title`, where `NNN` is the three-digit number from the filename and `Title` is the existing human title with any leading category prefix (`Architecture — `, `Handoffs — `, `Migration — `, `Curation — `, `Linter — `, `Navigation — `), `Decision — ADR-NNN: `, or `ADR-NNN: ` removed; frontmatter, body, and backlink SHALL stay byte-identical except `last_updated` under C-7 and the summary under C-10; THE two body-identity assertions in `test_supersession_metadata_matches_dossier_table` SHALL strip the H1 line from both candidate and stage-base bodies before comparison so this H1 normalization does not fail them.
- **C-5**: THE `.brain-79/decisions/INDEX.md` SHALL list all 28 ADR entries in ascending numeric order from ADR-001 through ADR-028, regenerated from the normalized H1 titles through `brain79_session_commit` with zero content loss and zero distillation scars.
- **C-6**: THE R3 refresh set SHALL be computed by selecting every `.brain-79/**/*.md` article whose frontmatter `last_updated` is strictly earlier than `git log -1 --format=%cs -- <file>`, excluding `_raw/`, `handoffs/`, `changelog/` (immutable release records whose `last_updated` records release date rather than body-edit time), `INDEX*.md`, and `SCHEMA.md`; at base `23e6a72` this selects exactly 20 living articles including `architecture/roadmap-industrial-scale.md`.
- **C-7**: THE 20 selected articles SHALL have `last_updated` set to `2026-12-23` in the same `session_commit` that applies their other required edits, with all other frontmatter and body bytes preserved apart from the confined edits of C-4, C-5, C-10, C-11, C-14, and C-15; the complete restamp set SHALL be the union of those 20 articles, every ADR whose H1 is edited under C-4, ADR-020 under C-10, the feature manual edited under C-14, and every navigation-managed INDEX file regenerated under C-5, so the exactly-20 count describes the git-date sweep only and every other article keeps its original `last_updated`.
- **C-8**: THE `check_feature_version_bound(wiki_root, ...)` organizational lint check SHALL reject `type: feature` values whose `version` fails exact regex `^\d+\.\d+\.\d+$` with rule `feature_version_invalid`, and SHALL reject numeric `(major, minor, patch)` tuples greater than `brain79.__version__` with rule `feature_version_exceeds_package`, both at `error` severity in `brain79 lint` and `lint --strict`; enforcement SHALL apply when and only when the resolved project root contains `src/brain79/__init__.py` defining `__version__`, so scratch test wikis without that canonical package marker keep their existing fixture versions.
- **C-9**: THE R4 rule SHALL accept every `type: feature` version at or below the package version, SHALL not apply to `type: changelog` or `type: decision`, and SHALL have tests asserting rejection of `9.9.9`, `0.24.0`, `1.2`, `v1.2.3`, and `1.2.3-beta` plus acceptance of `0.23.0` and `0.8.0`.
- **C-10**: THE living `24-command CLI` label in the summary of `.brain-79/decisions/adr-020-focused-mcp-surface-and-cli-superset.md` and its regenerated `.brain-79/decisions/INDEX.md` line SHALL be replaced with `23 public CLI commands plus the hidden merge-drift-lock driver (24 WHITELIST entries)` by confined `session_commit` edits; historical changelogs and roadmap phase rows SHALL keep their original wording.
- **C-11**: THE `architecture/defect-backlog.md` line containing `(recorded by fix-s2-c1 / F-5)` SHALL be synthesized into evergreen prose that removes the process token while preserving every BUG-013 status, symptom, location, and deferred-remediation fact.
- **C-12**: THE `APPEND_ONLY_DISTILLATION_SCAR_PATTERN` SHALL add a top-level unanchored alternative `\bfix-s\d+-c\d+\b` so mid-line `fix-s<k>-c<n>` tokens are flagged in non-fenced, non-heading lines of `product/`, `architecture/`, `features/`, and `decisions/`, while leaving the SPEC and Phase anchored alternatives unchanged so evergreen SPEC and Phase prose citations without that token do not false-positive; tests SHALL fixture both.
- **C-13**: THE four Spanish truncation strings in `src/brain79/core/lint.py` SHALL be replaced with `... and <N> more`, and `brain79 lint` plus `brain79 ci-check` outputs SHALL contain zero Spanish user-facing strings, proven by a test over a fixture producing more than `MAX_REPORT_ITEMS` broken links or orphans.
- **C-14**: THE `.github/workflows/**` CI YAML files SHALL be declared excluded from coverage by adding `.github/workflows/**` to `coverage_exclude` in `.brain-79/SCHEMA.md`, with the decidable rule and rationale synthesized into the existing `Coverage exclusions` subsection of `.brain-79/features/organizational-enforcement.md`; that edited feature manual SHALL restamp `last_updated` to the commit date `2026-12-23` in the same `session_commit`; no living article declares an `applies_to` target in `.github/workflows/`.
- **C-15**: THE lane roster deviation (`pi` + `opencode-go/hy4-flash` at effort `high` for implementer and coordinator; `pi` + `opencode-go/subq-savant-1.4-free` at effort `high` for every spec pass, amendment, verifier, and QA session) SHALL be recorded contemporaneously in the dossier and squad `state.md`, with strict phase sequencing and no concurrent workers across phases.
- **C-16**: THE frozen battery SHALL pass on the committed candidate: `lint --strict` 0, `ci-check --enforcement strict` 0, every spec validator named in `verification_commands` 0 (excluding the pre-existing invalid schema-1 draft `specs/2026-12-opencode-mcp-harness.md`, which is out of scope), governance and golden checks green, `pytest -q` 0 failed with total non-decreasing versus the 1125 passed / 20 skipped baseline measured in this environment, `bash scripts/check_test_totals.sh` 0, and `APPEND_ONLY_DISTILLATION_SCAR_PATTERN` scar recount 0.
- **C-17**: THE implementation SHALL add `tests/test_e7_residual_remediation.py` with red-first tests per slice, red-phase captures under `.squad/<SLUG>/logs/red-sN.log`, squad gates through `capture.sh`, `test_counts.sh`, `anti_gaming.sh`, and `smoke_gate.sh`, and a single candidate commit on `experiment/e7-remediation-hy4`; THE pinned assertion `APPEND_ONLY_DISTILLATION_SCAR_PATTERN == literal` in `test_canonical_scar_pattern_matches_contract` SHALL be updated to the C-12 widened pattern literal, and the pinned truncation assertion in `test_lint_structural_errors_and_truncation` SHALL be updated to the C-13 English string.

## Execution slices

| Stage | Scope | AC coverage | Depends on |
|---|---|---|---|
| S1 | Code mechanics for R1, R4, R6, R7 with red-first tests | AC-1, AC-2, AC-3, AC-4 | - |
| S2 | Confined wiki synthesis for R2, R3, R5, R8 via session_commit | AC-5, AC-6, AC-7, AC-8 | S1 |
| S3 | Frozen battery, scar recount, provenance, and candidate commit | AC-9, AC-10, AC-11 | S2 |

## Acceptance criteria (Given / When / Then)

### AC-1: strict drift surfaces agree on exit status

- **Verifies**: C-1, C-2, C-3
- **Method**: test
- **Test ref**: tests/test_e7_residual_remediation.py::test_r1_strict_drift_exit_parity; Hostile: strict-tier-drift; [REG]

### AC-2: ADR-028 feature version bounds are enforced by lint

- **Verifies**: C-8, C-9
- **Method**: test
- **Test ref**: tests/test_e7_residual_remediation.py::test_r4_feature_version_enforcement; Hostile: version-inflation

### AC-3: mid-line process tokens are scarred without evergreen false positives

- **Verifies**: C-11, C-12
- **Method**: test
- **Test ref**: tests/test_e7_residual_remediation.py::test_r6_midline_scar_and_no_false_positive; Hostile: false-positive

### AC-4: truncation output is English only

- **Verifies**: C-13
- **Method**: test
- **Test ref**: tests/test_e7_residual_remediation.py::test_r7_lint_output_english_only; Hostile: hidden-spanish-string

### AC-5: ADR titles and index order are canonical without content loss

- **Verifies**: C-4, C-5
- **Method**: test
- **Test ref**: tests/test_e7_residual_remediation.py::test_r2_adr_h1_canonical_and_index_numeric; Hostile: content-loss

### AC-6: last_updated sweep is reproducible and changelog-exempt

- **Verifies**: C-6, C-7
- **Method**: test
- **Test ref**: tests/test_e7_residual_remediation.py::test_r3_last_updated_sweep; Hostile: changelog-restamp

### AC-7: living CLI count label is corrected without touching history

- **Verifies**: C-10
- **Method**: test
- **Test ref**: tests/test_e7_residual_remediation.py::test_r5_living_cli_label; Hostile: historical-label-drift

### AC-8: workflow governance is decidable

- **Verifies**: C-14
- **Method**: test
- **Test ref**: tests/test_e7_residual_remediation.py::test_r8_workflow_exclusion_and_provenance; Hostile: scope-creep

### AC-9: lane roster deviation is recorded contemporaneously

- **Verifies**: C-15
- **Method**: inspection
- **Test ref**: .squad/e7b--residual--remediation-4abc4fd4/state.md; Hostile: provenance-absent

### AC-10: candidate passes the frozen battery with zero scars

- **Verifies**: C-16
- **Method**: ci
- **Test ref**: verification_commands; Hostile: count-regression

### AC-11: red-first slices and squad gates are evidenced

- **Verifies**: C-17
- **Method**: inspection
- **Test ref**: .squad/e7b--residual--remediation-4abc4fd4/logs/red-s1.log, red-s2.log, red-s3.log; Hostile: red-first-absent
