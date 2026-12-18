---
spec_schema: 2
spec_id: SPEC-202612-remove-handoff-feature
title: Remove the handoff feature before first publication
kind: refactor
status: draft
owner: xilax79
last_updated: 2026-12-18
dossier: specs/evidence/2026-12-remove-handoff-feature/dossier.md
depends_on: []
superseded_by:
context_refs:
  - .brain-79/decisions/adr-024-on-disk-format-stability-and-hierarchical-index.md
  - .brain-79/decisions/adr-016-handoff-freshness-and-authority-decay.md
  - .brain-79/architecture/roadmap-industrial-scale.md
  - specs/2026-12-phase-20-pypi-distribution.md
  - src/brain79/core/orient.py
  - src/brain79/core/session_commit.py
  - src/brain79/core/frontmatter.py
  - src/brain79/templates/SCHEMA.md
  - src/brain79/templates/SCHEMA_GENERAL.md
verification_commands:
  - uv run pytest -q tests/test_handoff_removal.py
  - uv run pytest -q tests/test_version_governance.py tests/test_symmetry.py tests/test_format_stability_contract.py
  - uv run mypy src tests
  - uv run brain79 lint --strict
adversarial:
  status: pending
  reviewer: pending
  rounds: 0
frozen_sha256: PENDING
---

# Remove the handoff feature before first publication

## Invariants and non-goals

- The two-call protocol survives unchanged: `brain79_orient` briefs at session start and `brain79_session_commit` commits atomically at session end.
- No replacement artifact is introduced: no task-state article type, no personal-local store, no export/import command.
- Harness-native compaction (pi, Claude Code, Codex) is untouched; this spec neither reads nor writes harness session state.
- The wiki on-disk format changes only by subtraction: `schema_version` 3 becomes 4, and every difference is a removal listed in the contract.
- Pull-request drift gates, AST guards, ripple checks, and the 64,000-character orient inline cap keep current behavior.
- First PyPI publication (Phase 20) is out of scope and is not performed by this spec.
- Rollback exists only before first PyPI publication and is a plain `git revert`; after publication there is no rollback promise, forward-fix only.
- Git history is never rewritten: handoff files already committed in a user's history stay in that history.

## Behavioral contract

- **C-1**: WHEN `brain79_orient` runs (MCP or CLI) on a wiki in any state, THE output SHALL contain no handoff section, no handoff body, and no handoff pointer; output sections are the routing index, governing articles, and any pre-existing foundational banner.
- **C-2**: WHEN `brain79_session_commit` is invoked with a `handoff` argument, THE MCP tool schema SHALL NOT declare a `handoff` parameter and THE CLI parser SHALL reject the flag with exit 2; WHEN a commit carries no writes, no edits, no `session_summary`, and no verified articles, THE commit SHALL fail with the empty-session error.
- **C-3**: WHEN the CLI dispatcher resolves a subcommand, THE whitelists SHALL NOT contain `handoff-write`, `handoff-read`, or `handoff-purge`; invoking any of the three names SHALL exit 2 as an unknown command, and `brain79 --help` SHALL list none of them.
- **C-4**: WHEN `brain79 init` or `brain79 bootstrap` creates a wiki, THE created tree SHALL NOT contain a `handoffs/` directory; THE SCHEMA templates SHALL declare `schema_version: 4` with no `handoff_layout` key and no `handoff` managed-directory row; THE `.gitattributes` template SHALL NOT contain a `handoffs/**` line; `CURRENT_SCHEMA_VERSION` SHALL equal `4`.
- **C-5**: WHILE a wiki still declares `schema_version: 3` and contains files under `handoffs/`, THE reader paths for orient, session_commit, lint, and ci-check SHALL complete without error caused by the legacy layout, and lint SHALL NOT emit type-location errors for files under `handoffs/`.
- **C-6**: WHEN `brain79 migrate` runs on a `schema_version: 3` wiki, dry-run SHALL list the v3-to-v4 changes without modifying files; `--apply` SHALL rewrite SCHEMA to version 4 (handoff keys and rows removed, all other keys and extensions preserved byte-for-byte), copy each file under `handoffs/` verbatim to `_raw/sessions/` under its basename (on basename collision with different bytes, append `-2`, `-3`, … in sorted source order; identical bytes keep one copy), then remove the `handoffs/` tree; a second `--apply` SHALL be a byte-identical no-op.
- **C-7**: WHEN `brain79 doctor` inspects a wiki with `schema_version: 3` or files under `handoffs/`, THE report SHALL contain one warning item naming the C-6 migration as remediation; `brain79 doctor --fix` SHALL apply the C-6 migration.
- **C-8**: THE modules `src/brain79/core/handoff.py` and `src/brain79/core/handoff_freshness.py` SHALL NOT exist, and zero files under `src/brain79/` SHALL import either module or reference the identifiers `write_handoff`, `read_handoff`, or `compute_handoff_freshness`.
- **C-9**: WHEN a research-type session commits with only a `session_summary` and zero article writes, THE pure-research persistence guard in `session_commit` SHALL reject the commit exactly as it does on the pre-removal code for the same input; removing handoff code SHALL NOT move, rename, or alter that guard.
- **C-10**: WHILE lifecycle hooks (SessionStart/Stop) run, THE hook code SHALL NOT read or write any handoff artifact; all other hook behavior (drift notice on stop) SHALL keep its current observable output for the same inputs.
- **C-11**: WHEN this spec lands, THE files `README.md`, `llms.txt`, `USER_GUIDE.md`, `ARCHITECTURE.md`, `AGENTS.md`, `CLAUDE.md`, `CHANGELOG.md`, and the templates under `src/brain79/templates/` SHALL contain zero case-insensitive occurrences of `handoff`, except: historical entries already in `CHANGELOG.md`, one upgrade paragraph in `USER_GUIDE.md` naming the v3-to-v4 migration, and ADR-025 supersession notes inside `.brain-79/`; `.brain-79/` SHALL gain ADR-025 superseding ADR-002, ADR-016, and the scoped-handoff clauses of ADR-024, SHALL NOT contain `features/handoff-continuity.md`, and its INDEX and drift records SHALL be regenerated by the normal write paths.
- **C-12**: WHEN `brain79_session_commit` commits writes or edits, THE transaction SHALL apply its pre-removal validation, ripple, AST-guard, and lockfile passes in the same order with the same rejection texts, minus only the former handoff write pass; `brain79_orient` SHALL keep the 64,000-character inline cap and the three-signal ranking unchanged.

## Execution slices

| Stage | Scope | AC coverage | Depends on |
|---|---|---|---|
| S1 | Interfaces: orient output, session_commit surface, CLI whitelist and help | AC-1, AC-2, AC-3 | - |
| S2 | Schema v4: templates, init/bootstrap creation, frontmatter constant, dual-read tolerance | AC-4, AC-5 | S1 |
| S3 | Migration and doctor: v3-to-v4 migrate, legacy preservation copies, doctor warning and `--fix` | AC-6, AC-7 | S2 |
| S4 | Deletion: handoff modules and imports removed; research guard behavior pinned unchanged | AC-8, AC-9, AC-10 | S1 |
| S5 | Documentation and wiki sync: root docs, templates prose, llms.txt, ADR-025, article retirement, INDEX and drift regeneration | AC-11, AC-12 | S2, S3, S4 |

## Acceptance criteria (Given / When / Then)

### AC-1: orient never surfaces a handoff

- **Verifies**: C-1
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_orient_has_no_handoff_section_on_legacy_wiki; Hostile: foreign-stale-inline

### AC-2: session_commit surface has no handoff input

- **Verifies**: C-2
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_session_commit_rejects_handoff_argument; Hostile: silent-ignore

### AC-3: handoff CLI subcommands are unknown commands

- **Verifies**: C-3
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_handoff_subcommands_exit_2; Hostile: alias-survival

### AC-4: fresh wikis are born at schema version 4 without handoffs

- **Verifies**: C-4
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_init_creates_no_handoffs_dir; Hostile: template-drift

### AC-5: legacy v3 wikis stay readable and lint-clean of legacy errors

- **Verifies**: C-5
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_v3_wiki_dual_read; Hostile: legacy-crash

### AC-6: migrate preserves legacy handoff bytes under _raw/sessions

- **Verifies**: C-6
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_migrate_v3_to_v4_preserves_bytes_idempotent; Hostile: data-loss

### AC-7: doctor flags legacy handoffs and --fix migrates

- **Verifies**: C-7
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_doctor_flags_legacy_handoffs; Hostile: silent-skip

### AC-8: handoff modules and references are deleted

- **Verifies**: C-8
- **Method**: ci
- **Test ref**: tests/test_handoff_removal.py::test_no_handoff_imports_in_src; Hostile: dead-code-survival

### AC-9: research persistence guard behavior is unchanged

- **Verifies**: C-9
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_research_guard_unchanged; Hostile: guard-collateral

### AC-10: lifecycle hooks emit no handoff behavior

- **Verifies**: C-10
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_lifecycle_hooks_no_handoff; Hostile: hook-side-effect

### AC-11: docs and wiki carry no handoff surface outside the closed exception set

- **Verifies**: C-11
- **Method**: ci
- **Test ref**: tests/test_handoff_removal.py::test_docs_zero_handoff_occurrences; Hostile: doc-drift

### AC-12: commit transaction and orient budget behave as before minus handoff

- **Verifies**: C-12
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_commit_rejections_unchanged; Hostile: collateral-regression
