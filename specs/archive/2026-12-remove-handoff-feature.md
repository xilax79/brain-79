---
spec_schema: 2
spec_id: SPEC-202612-remove-handoff-feature
title: Remove the handoff feature before first publication
kind: refactor
status: implemented
owner: xilax79
last_updated: 2026-12-18
dossier: specs/archive/2026-12-remove-handoff-feature/evidence/dossier.md
depends_on: []
superseded_by:
context_refs:
  - .brain-79/decisions/adr-024-on-disk-format-stability-and-hierarchical-index.md
  - .brain-79/decisions/adr-016-handoff-freshness-and-authority-decay.md
  - src/brain79/core/orient.py
  - src/brain79/core/session_commit.py
  - src/brain79/templates/SCHEMA.md
verification_commands:
  - uv run pytest -q tests/test_handoff_removal.py tests/test_version_governance.py tests/test_symmetry.py tests/test_format_stability_contract.py
  - uv run mypy src tests
  - uv run brain79 lint --strict
adversarial:
  status: passed
  reviewer: pi/opencode-go/deepseek-v4.1-flash@high
  rounds: 4
frozen_sha256: f01cffb9cf33875f9c16a5a559748a8fc26f1802be00217b579812f640271c27
---

# Remove the handoff feature before first publication

## Invariants and non-goals

- The two-call protocol survives unchanged: `brain79_orient` briefs at session start and `brain79_session_commit` commits atomically at session end.
- No replacement artifact is introduced: no task-state article type, no personal-local store, no export/import command.
- Harness-native compaction (pi, Claude Code, Codex) is untouched; this spec neither reads nor writes harness session state. First PyPI publication (Phase 20) is out of scope.
- The wiki on-disk format changes only by subtraction: `schema_version` 3 becomes 4, and every difference is a removal listed in the contract. Git history is never rewritten.
- Pull-request drift gates, AST guards, ripple checks, and the 64,000-character orient inline cap keep current behavior.
- Rollback exists only before first PyPI publication and is a plain `git revert`; after publication there is no rollback promise, forward-fix only.

## Behavioral contract

- **C-1**: WHEN `brain79_orient` runs (MCP or CLI) on a wiki in any state, THE output SHALL contain no handoff state section, no handoff body, and no handoff file pointer; every other orient section SHALL keep its current behavior for the same inputs, including the Active Schema Summary printing the legacy `handoffs/` managed-directory row on an unmigrated `schema_version: 3` wiki until C-6 migration.
- **C-2**: WHEN a commit payload (CLI JSON via `--stdin`/`--file`, or the MCP `args` dict) contains a top-level `handoff` key, THE commit SHALL fail before writing any file, with exit 2 on the CLI and an error result naming `handoff` on MCP; WHEN a commit carries no writes, no edits, no `session_summary`, no verified articles, and no top-level `handoff` key, THE commit SHALL fail with the empty-session error, whose text SHALL NOT mention `handoff`.
- **C-3**: WHEN the CLI dispatcher resolves a subcommand, THE whitelists SHALL NOT contain `handoff-write`, `handoff-read`, or `handoff-purge`; invoking any of the three names SHALL exit 2 as an unknown command, and `brain79 --help` SHALL list none of them.
- **C-4**: WHEN `brain79 init` or `brain79 bootstrap` creates a wiki, THE created tree SHALL NOT contain a `handoffs/` directory; THE SCHEMA templates SHALL declare `schema_version: 4` with no `handoff_layout` key and no `handoff` managed-directory row; THE `GITATTRIBUTES_RULES` list in `src/brain79/core/init_project.py` SHALL NOT contain the `handoffs/** !merge` entry; `CURRENT_SCHEMA_VERSION` SHALL equal `4`; WHILE any SCHEMA-writing path runs (`init`, `sync_schema_file` via `update-project`, `doctor --fix`, migration), THE written SCHEMA SHALL NOT contain a `handoff_layout` key.
- **C-5**: WHILE a wiki still declares `schema_version: 3` and contains files under `handoffs/`, THE reader paths for orient, session_commit, lint, and `ci-check` SHALL complete without error caused by the legacy layout, and lint SHALL NOT emit type-location errors for files under `handoffs/`.
- **C-6**: WHEN `brain79 migrate` runs on a wiki declaring `schema_version: 3` or containing files under `handoffs/`, dry-run SHALL list the v3-to-v4 changes without modifying files; `--apply` SHALL rewrite SCHEMA to version 4 (handoff keys and rows removed, all other keys and extensions preserved byte-for-byte) and copy each regular file under `handoffs/` except a basename of `.gitkeep`, processed in sorted relative-path order, verbatim to `_raw/sessions/<source basename>` and NEVER overwriting an existing destination (identical bytes keep one copy; different bytes insert `-2`, `-3`, … before a trailing `.md` extension or append them at the end of the basename when it has none, testing each candidate against earlier copies and pre-existing `_raw/sessions/` files);
  THE `handoffs/` tree SHALL be removed only after every copy succeeds; on any copy failure THE run SHALL exit nonzero leaving `handoffs/` untouched (copies already made remain; a rerun on the resulting mixture completes the rest); a second successful `--apply` SHALL be a byte-identical no-op.
- **C-7**: WHEN `brain79 doctor` inspects a wiki with `schema_version: 3` or files under `handoffs/`, THE report SHALL contain one warning item naming the C-6 migration as remediation; `brain79 doctor --fix` SHALL apply the C-6 migration.
- **C-8**: THE modules `src/brain79/core/handoff.py` and `src/brain79/core/handoff_freshness.py` SHALL NOT exist, and zero files under `src/brain79/` SHALL import either module or reference the identifiers `write_handoff`, `read_handoff`, or `compute_handoff_freshness`.
- **C-9**: WHEN a commit payload carries only a `session_summary` (no writes, no edits, no verified articles) and no top-level `handoff` key, THE retired knowledge-session rejection SHALL NOT fire: on a clean working tree THE commit SHALL succeed writing the raw session log only, and on a dirty tree THE pre-removal ripple rejection SHALL still apply unchanged; the former `validate_handoff_params` knowledge-session rejection AND the handoff-keyed pure-research ripple exemption SHALL be retired with the handoff module and SHALL NOT be re-implemented at any other surface by this spec, so every accepted input keeps its pre-removal no-handoff behavior.
- **C-10**: WHILE lifecycle hooks (SessionStart/Stop) run, THE hook code SHALL NOT read or write any handoff artifact; all other hook behavior (drift notice on stop) SHALL keep its current observable output for the same inputs.
- **C-11**: WHEN this spec lands, THE files `README.md`, `llms.txt`, `USER_GUIDE.md`, `ARCHITECTURE.md`, `AGENTS.md`, `CLAUDE.md`, `CHANGELOG.md`, and the templates under `src/brain79/templates/` SHALL contain zero case-insensitive occurrences of `handoff`, except: historical entries already in `CHANGELOG.md`, one upgrade paragraph in `USER_GUIDE.md` naming the v3-to-v4 migration, and ADR-025 supersession notes inside `.brain-79/`; `.brain-79/` SHALL gain ADR-025 superseding ADR-002, ADR-016, and the scoped-handoff clauses of ADR-024, SHALL NOT contain `features/handoff-continuity.md`, and its INDEX and drift records SHALL be regenerated by the normal write paths.
- **C-12**: WHEN `brain79_session_commit` commits writes or edits, THE transaction SHALL apply its pre-removal validation, ripple, AST-guard, and lockfile passes in the same order with the same rejection texts, minus only the former handoff write pass; `brain79_orient` SHALL keep the 64,000-character inline cap and the three-signal ranking unchanged.

## Execution slices

| Stage | Scope | AC coverage | Depends on |
|---|---|---|---|
| S1 | Interfaces: orient output, session_commit surface, CLI whitelist and help | AC-1, AC-2, AC-3, AC-12, AC-15, AC-16, AC-17 | - |
| S2 | Schema v4: templates, init/bootstrap creation, frontmatter constant, dual-read tolerance | AC-4, AC-5, AC-13, AC-20 | S1 |
| S3 | Migration and doctor: v3-to-v4 migrate, legacy preservation copies, doctor warning and `--fix` | AC-6, AC-7, AC-18, AC-19 | S2 |
| S4 | Deletion: handoff modules and imports removed; knowledge rejection retired, summary-only behavior pinned | AC-8, AC-9, AC-10 | S1 |
| S5 | Documentation and wiki sync: root docs, templates prose, llms.txt, ADR-025, article retirement, INDEX and drift regeneration | AC-11, AC-14 | S2, S3, S4 |

## Acceptance criteria (Given / When / Then)
### AC-1: orient never surfaces a handoff
- **Verifies**: C-1
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_orient_has_no_handoff_section_on_legacy_wiki; Hostile: foreign-stale-inline
### AC-2: session_commit surface has no handoff input and handoff-key precedence over empty-session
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
### AC-6: migrate preserves legacy bytes with collision naming under _raw/sessions
- **Verifies**: C-6
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_migrate_v3_to_v4_preserves_bytes_idempotent; Hostile: data-loss
### AC-7: doctor flags legacy handoffs and --fix migrates
- **Verifies**: C-7
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_doctor_flags_legacy_handoffs; Hostile: silent-skip
### AC-8: handoff modules and references are deleted
- **Verifies**: C-8
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_no_handoff_imports_in_src; Hostile: dead-code-survival
### AC-9: summary-only commit keeps pre-removal behavior on clean and dirty trees
- **Verifies**: C-9
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_summary_only_commit_succeeds; Hostile: guard-collateral
### AC-10: lifecycle hooks emit no handoff behavior
- **Verifies**: C-10
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_lifecycle_hooks_no_handoff; Hostile: hook-side-effect
### AC-11: docs and wiki carry no handoff surface outside the closed exception set
- **Verifies**: C-11
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_docs_zero_handoff_occurrences; Hostile: doc-drift
### AC-12: commit transaction and orient budget behave as before minus handoff
- **Verifies**: C-12
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_commit_rejections_unchanged; Hostile: collateral-regression
### AC-13: templates, version constant, and gitattributes rules carry no handoff element
- **Verifies**: C-4
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_templates_schema_v4_no_handoff; Hostile: template-drift
### AC-14: governing wiki records supersession and retires the handoff article
- **Verifies**: C-11
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_wiki_adr025_supersedes_handoff_adrs; Hostile: wiki-drift
### AC-15: orient inline cap and ranking are unchanged
- **Verifies**: C-12
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_orient_budget_unchanged; Hostile: collateral-regression
### AC-16: MCP session_commit schema declares no handoff parameter
- **Verifies**: C-2
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_mcp_schema_has_no_handoff_parameter; Hostile: silent-ignore
### AC-17: empty-session error text omits handoff
- **Verifies**: C-2
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_empty_session_error_omits_handoff; Hostile: stale-text
### AC-18: failed copy aborts nonzero and rerun completes the migration
- **Verifies**: C-6
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_migrate_copy_failure_then_rerun; Hostile: partial-failure
### AC-19: migrate dry-run lists changes and modifies nothing
- **Verifies**: C-6
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_migrate_dry_run_no_modifications; Hostile: silent-apply
### AC-20: update-project and migration SCHEMA writers never re-add handoff_layout
- **Verifies**: C-4
- **Method**: test
- **Test ref**: tests/test_handoff_removal.py::test_schema_writers_never_readd_handoff_layout; Hostile: writer-regression
