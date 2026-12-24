---
spec_schema: 2
spec_id: SPEC-202612-spec-contract-reconciliation
title: Reconcile the external spec contract with spec79 schema 2
kind: refactor
status: in_progress
owner: xilax79
last_updated: 2026-12-21
dossier: specs/evidence/2026-12-spec-contract-reconciliation/dossier.md
depends_on: []
superseded_by:
context_refs:
  - docs/wiki-quality-plan-implementation.md
  - docs/wiki-quality-audit-2026-12.md
  - .brain-79/decisions/adr-019-external-specs-and-requirements-standard.md
  - .brain-79/decisions/adr-024-on-disk-format-stability-and-hierarchical-index.md
  - tests/test_specs_governance.py
verification_commands:
  - uv run pytest -q tests/test_specs_governance.py
  - uv run pytest -q tests/test_transitive_drift_and_ripple.py::test_golden_wiki_blueprint_verification
  - uv run pytest -q tests/test_phase11_release_docs.py tests/test_public_readiness.py
  - uv run pytest -q
  - uv run brain79 lint --strict
  - uv run brain79 ci-check --enforcement strict
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-spec-contract-reconciliation.md --specs-root specs
  - bash scripts/check_test_totals.sh
adversarial:
  status: passed
  reviewer: pi/opencode-go/deepseek-v4.1-flash@high; pi/opencode-go/subq-savant-1.4-free@high
  rounds: 14
frozen_sha256: 13287be33c8531ca405711201928343167ea910c1882e03f72c54d966f86ce3d
---

# Reconcile the external spec contract with spec79 schema 2

## Invariants and non-goals

- Scar purging, roadmap compaction, and every product mechanism from the audit stay out of scope; later stages own them, and no change to `src/brain79/` runtime code or the wiki on-disk format, no version bump, and no change to any spec file that already exists at the stage base is in scope.
- `specs/TEMPLATE.md`, managed `AGENTS.md` and `CLAUDE.md` blocks, and harness protocol templates stay byte-identical; a later stage owns their regeneration.
- Frozen schema-1 specs stay frozen schema-1 specs; this spec migrates no existing spec to schema 2, `main` stays untouched, and nothing is pushed; rollback is a plain revert of the stage merge before first publication.

## Behavioral contract

- **C-1**: THE repository SHALL contain `.brain-79/decisions/adr-026-spec79-schema-2-contract.md` with frontmatter `type: decision`, `status: accepted`, `date: 2026-12-21`, `last_updated: 2026-12-21`, `deciders: [xilax79]`, a one-line `summary`, `related` containing `decisions/adr-019-external-specs-and-requirements-standard.md`, a closing backlink to `../INDEX.md` in the form `[← Back to Index](../INDEX.md)`, and `## Context`, `## Decision`, `## Consequences`, and `## Status` sections with acceptance recorded in `## Status`.
- **C-2**: ADR-026 SHALL state that schema 2 is the default contract for every new specification.
- **C-3**: ADR-026 SHALL state that a specification frozen under schema 1 stays schema 1 and is never migrated.
- **C-4**: ADR-026 SHALL state that `specs/TEMPLATE.md` remains the schema-1 template until a later stage regenerates it, and new schema-1 specifications MAY still be authored from it during the transition.
- **C-5**: ADR-026 SHALL name the spec79 schema-2 template as the authoring surface for new schema-2 specifications.
- **C-6**: ADR-026 SHALL enumerate the adopted schema-2 elements as a closed list: the `spec_schema: 2` frontmatter marker; exactly the four schema-2 H2 sections (`Invariants and non-goals`, `Behavioral contract`, `Execution slices`, `Acceptance criteria (Given / When / Then)`) with contiguous `C-<n>` contract items; `AC-<n>` entries verifying `C-<n>` ids; an unfrozen dossier at `specs/evidence/<spec-stem>/dossier.md` for active specs and at `specs/archive/<spec-stem>/evidence/dossier.md` after closure, where `<spec-stem>` is the specification filename without the `.md` suffix; a priced two-pass adversarial review; `frozen_sha256` over the canonical contract hash; lifecycle transitions only through `close_spec.sh`; and frozen `verification_commands`.
- **C-7**: ADR-026 SHALL contain a supersession table with exactly nine rows, one per ADR-019 locator: line 61 allowed subdirectories; line 68 template sentence; line 69 frontmatter list; line 70 sections list; lines 71-72 approval gate; line 73 mid-flight changes; line 83 allowed subdirectories; line 84 validation sentence; line 85 closure gate, each row quoting the locator fragment and naming its replacement, under the exact Markdown heading `### Superseded clauses` immediately above the table.
- **C-8**: THE rows for lines 61 and 83 SHALL supersede their sentences for specifications of both schemas.
- **C-9**: THE other seven rows SHALL supersede only as applied to schema-2 specifications.
- **C-10**: THE lines 71-72 row SHALL retain owner approval, the draft-implementation prohibition, and the line-72 enforcement note for schema-2 specifications.
- **C-11**: THE line 84 row SHALL retain, for schema-2 specifications, the template-sections check and filename correspondence and global uniqueness and status hygiene and `Method:` values in {test, inspection, demo, ci} checks.
- **C-12**: ADR-026 SHALL enumerate the ADR-019 clauses that stand unchanged: section 1 scope, section 2 threshold, section 3 naming and lifecycle states and single archive rule, section 5 one-way boundary, and the section 6 one-way boundary and spec-like-file blocks and filename correspondence and global uniqueness and status hygiene and `Method:` values in {test, inspection, demo, ci} and template-sections checks.
- **C-13**: ADR-026 SHALL record the transitional exception that the `AGENTS.md` and `CLAUDE.md` Project-notes authoring pointers and the roadmap authoring sentence remain legacy pointers until the later regeneration stage, with ADR-026 governing authoring from adoption.
- **C-14**: ADR-019 SHALL gain, inside its existing `## Status` section, a statement that the clauses enumerated in ADR-026 are superseded as mapped there and every other clause stands.
- **C-15**: ADR-019 SHALL retain `status: accepted`.
- **C-16**: ADR-019 `related` SHALL gain `decisions/adr-026-spec79-schema-2-contract.md`.
- **C-17**: ADR-019 `last_updated` SHALL equal the C-1 date.
- **C-18**: WHEN the candidate diff is compared with the stage-base commit `26798d297b95bc2fd8684fde879405cf36a067a6`, THE ADR-019 diff SHALL touch no line outside `## Status`, `related`, and `last_updated`.
- **C-19**: WHEN `validate_specs_directory` runs, THE validator SHALL accept a child directory directly under `specs/evidence/` whose name equals the filename stem of a `specs/*.md` file other than `TEMPLATE.md` whose status after `strip().lower()` is `draft`, `approved`, or `in_progress`.
- **C-20**: WHEN a child directory directly under `specs/evidence/` matches no specification under the C-19 predicate, THE validator SHALL report an error naming that directory.
- **C-21**: WHEN an entry directly under `specs/evidence/` is not a directory, THE validator SHALL report an error naming that entry.
- **C-22**: WHEN a top-level directory directly under `specs/` is neither `archive` nor `evidence`, THE validator SHALL report an error naming that directory.
- **C-23**: WHEN a schema-2 specification lacks a `dossier` field or declares it empty, null, or non-string, THE validator SHALL report an error naming that specification file.
- **C-24**: WHEN an active schema-2 specification declares `dossier`, THE value SHALL equal `specs/evidence/<spec-stem>/dossier.md` resolved from the repository root as a literal string, so a `./`-prefixed or absolute value fails even when it resolves to the same file.
- **C-25**: WHEN an active schema-2 specification declares `dossier`, THE declared path SHALL resolve to an existing file.
- **C-26**: WHEN an archived schema-2 specification declares `dossier`, THE value SHALL equal `specs/archive/<spec-stem>/evidence/dossier.md` resolved from the repository root as a literal string, so a `./`-prefixed or absolute value fails even when it resolves to the same file.
- **C-27**: WHEN an archived schema-2 specification declares `dossier`, THE declared path SHALL resolve to an existing file.
- **C-28**: WHEN a C-23 through C-27 violation is reported, THE error SHALL name the specification file.
- **C-29**: THE test `test_governance_allows_evidence_dir_for_active_schema2_spec` SHALL assert that a temporary specs tree with an active schema-2 spec and its matched evidence directory produces an empty error list.
- **C-30**: THE test `test_governance_rejects_orphan_evidence_dir` SHALL assert that a temporary specs tree whose evidence child matches no active spec produces an error naming that child.
- **C-31**: THE test `test_governance_rejects_stray_file_under_evidence` SHALL assert that a temporary specs tree with a regular file directly under `specs/evidence/` produces an error naming that file.
- **C-32**: THE test `test_governance_requires_active_schema2_dossier_file` SHALL assert that an active schema-2 spec whose dossier file is absent produces an error naming the spec, and that creating the dossier file at the C-24 path clears that error.
- **C-33**: THE test `test_governance_rejects_missing_dossier_field` SHALL assert that an active schema-2 spec without a `dossier` field produces an error naming the spec.
- **C-34**: THE test `test_governance_rejects_wrong_active_dossier_path` SHALL assert that an active schema-2 spec whose declared dossier path differs from the C-24 path produces an error naming the spec even when the declared file exists.
- **C-35**: THE test `test_governance_rejects_wrong_archived_dossier_path` SHALL assert that an archived schema-2 spec whose declared dossier path differs from the C-26 path produces an error naming the spec even when the declared file exists.
- **C-36**: THE existing tests `test_validate_spec_file_accepts_valid_active_and_implemented_specs` and `test_validate_spec_file_catches_negative_cases` SHALL pass with every assertion unchanged, and fixture construction inside them MAY gain only the `dossier` field and file that C-23 and C-26 require for the schema-2 sample.
- **C-37**: THE module docstring of `tests/test_specs_governance.py` SHALL contain the phrase `ADR-019 as amended by ADR-026`.
- **C-38**: THE `validate_spec_file` docstring SHALL contain the phrase `ADR-019 as amended by ADR-026`.
- **C-39**: THE subdirectory rejection message for a top-level `specs/` directory SHALL contain the offending path and the substrings `specs/archive/`, `specs/evidence/`, and `specs/archive/legacy/`.
- **C-40**: WHEN the candidate diff is compared with the stage-base commit in C-18, THE diff SHALL NOT modify `specs/TEMPLATE.md`, `specs/2026-12-opencode-mcp-harness.md`, `specs/2026-12-phase-20-pypi-distribution.md`, or any file under `specs/archive/`.
- **C-41**: WHEN the candidate diff is compared with the stage-base commit in C-18, THE diff SHALL be empty for `pyproject.toml`, `CHANGELOG.md`, `AGENTS.md`, `CLAUDE.md`, `.brain-79/architecture/roadmap-industrial-scale.md`, `.brain-79/SCHEMA.md`, every file under `src/brain79/`, and every file under `.brain-79/` outside `decisions/`, `.brain-79/architecture/current-state.md` (confined to one bullet beginning `- **External specification contract (ADR-026)**:` whose sentence mentions ADR-019, placed in the `## System invariants and invariant guards` section, plus `last_updated`, written in the same `brain79_session_commit` call as the ADR-026 and ADR-019 writes), `INDEX.md`, per-section `INDEX.md` and `INDEX-<0..f>.md` shards, `drift.lock`, and `_raw/`, with changes under those excepted `.brain-79/` paths permitted only through `brain79_session_commit` for the ADR-026 and ADR-019 writes and the confined `.brain-79/architecture/current-state.md` bullet in the same call.
- **C-42**: WHEN the candidate diff is compared with the stage-base commit in C-18, THE file `.brain-79/features/version-governance.md` SHALL be byte-identical.
- **C-43**: WHEN the implementation commits any `.brain-79/` change, THE change SHALL be written only through `brain79_session_commit`, integrated inside the owning `##` section of the target article, with `last_updated` refreshed in the same commit.
- **C-44**: WHEN the frozen verification battery runs at the candidate commit, THE run SHALL exit 0 for `brain79 lint --strict` with 0 errors and 0 warnings, for `brain79 ci-check --enforcement strict`, for the specifications governance tests, for the golden blueprint test, for the release-docs tests, for the public-readiness tests, and for the full suite `uv run pytest -q`.
- **C-45**: THE repository SHALL contain `scripts/check_test_totals.sh` whose no-argument mode runs `uv run pytest -q` and parses its output and whose capture-file mode (optional first argument) parses the given file instead of running pytest.
- **C-46**: THE thresholds SHALL be `total >= 1048`, `skipped <= 20`, `failed = 0`, `errors = 0`, `xfailed = 0`, and `xpassed = 0`, with the base measurement at the stage-base commit in the authoring environment recorded as 1028 passed, 20 skipped, 0 failed, 0 xfailed, 0 xpassed, 0 errors, 1048 total.
- **C-47**: WHEN `bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" <spec> --specs-root specs` runs over this specification and over every other active specification under `specs/` except `specs/2026-12-opencode-mcp-harness.md` (kept byte-identical by C-40; `specs/TEMPLATE.md` is not a specification), THE run SHALL exit 0 for each.
- **C-48**: THE test `test_governance_rejects_missing_archived_dossier_file` SHALL assert that an archived schema-2 spec declaring the C-26 path while that file is absent produces an error naming the spec.
- **C-49**: WHEN `specs/evidence` or `specs/archive` exists and is not a directory, THE validator SHALL report an error naming that path.
- **C-50**: THE lines 71-72 row SHALL replace, for schema-2 specifications, the approval mechanism with `close_spec.sh` after a pass-2 PASS verdict and the open-questions precondition with the spec79 validator gate for approved status.
- **C-51**: THE line 84 row SHALL supersede, for schema-2 specifications only, the complete traceability check and the existing-`related_wiki` check and the zero-open-questions check.
- **C-52**: THE squad coordinator SHALL record in the run state file `.squad/<SLUG>/state.md` gate log the session-commit outcome, the articles written, and the changed paths before the git commit lands and the new commit SHA immediately after it lands.
- **C-53**: WHEN `scripts/check_test_totals.sh` runs, THE script SHALL read the final pytest summary line counts from the undecorated summary line for passed, failed, skipped, xfailed, xpassed, and errors, print `total=<N> passed=<N> failed=<N> skipped=<N> xfailed=<N> xpassed=<N> errors=<N>` where `total = passed + failed + skipped + xfailed + xpassed + errors` with absent segments counting as 0, and exit nonzero when any C-46 threshold fails or no summary line parses (printing no counts line in the no-summary case); in no-argument mode the script parses its own captured `uv run pytest -q` output and also exits nonzero when that run exits nonzero, while in capture-file mode only the threshold and parse rules apply.
- **C-54**: THE test `test_governance_rejects_evidence_path_not_directory` SHALL assert that a temporary specs tree with a regular file at `specs/evidence` produces an error naming `specs/evidence`, and that a regular file at `specs/archive` produces an error naming `specs/archive`.
- **C-55**: WHEN grep runs over the candidate tree, THE patterns `ADR-026` in `.brain-79/decisions/adr-019-external-specs-and-requirements-standard.md`, `ADR-019 as amended by ADR-026` in `tests/test_specs_governance.py`, `### Superseded clauses` in `.brain-79/decisions/adr-026-spec79-schema-2-contract.md`, `specs/evidence/` and `specs/archive/legacy/` in `tests/test_specs_governance.py` SHALL each match at least once.
- **C-56**: THE test `test_governance_docstrings_name_amended_contract` SHALL assert that the module docstring of `tests/test_specs_governance.py` and the `validate_spec_file` docstring each contain the phrase `ADR-019 as amended by ADR-026`.
- **C-57**: THE test `test_governance_top_level_rejection_message_names_permitted_set` SHALL assert that the error reported for a temporary top-level `specs/drafts/` directory contains that path and the substrings `specs/archive/`, `specs/evidence/`, and `specs/archive/legacy/`.
- **C-58**: THE file `tests/fixtures/failing_capture.log` SHALL contain exactly the single line `1027 passed, 20 skipped, 1 xfailed in 999.9s`.

## Execution slices

| Stage | Scope | AC coverage | Depends on |
|---|---|---|---|
| S1 | ADR-026 adoption, ADR-019 evolution note, and the confined `architecture/current-state.md` one-bullet distillation through the wiki write path | AC-1, AC-2, AC-3, AC-10, AC-11 | - |
| S2 | Governance alignment in `tests/test_specs_governance.py` | AC-4, AC-5, AC-6, AC-7, AC-8, AC-9 | S1 |
| S3 | Frozen battery on the reconciled tree, `scripts/check_test_totals.sh` creation, and `tests/fixtures/failing_capture.log` creation | AC-12 | S2 |

## Acceptance criteria (Given / When / Then)

### AC-1: adoption record states default, legacy retention, transition, and elements
- **Verifies**: C-1, C-2, C-3, C-4, C-5, C-6
- **Method**: inspection
- **Test ref**: inspection; Hostile: missing-field
### AC-2: supersession table maps nine locators with standing clauses and the exception
- **Verifies**: C-7, C-8, C-9, C-10, C-11, C-12, C-13, C-50, C-51
- **Method**: inspection
- **Test ref**: inspection; Hostile: blanket-supersession
### AC-3: predecessor decision changes only where the contract allows
- **Verifies**: C-14, C-15, C-16, C-17, C-18
- **Method**: inspection
- **Test ref**: inspection; Hostile: wholesale-rewrite
### AC-4: matched evidence accepted and orphan evidence rejected
- **Verifies**: C-19, C-20
- **Method**: test
- **Test ref**: tests/test_specs_governance.py::test_governance_allows_evidence_dir_for_active_schema2_spec, tests/test_specs_governance.py::test_governance_rejects_orphan_evidence_dir; Hostile: orphan-survival
### AC-5: stray evidence entries and foreign subdirectories rejected
- **Verifies**: C-21, C-22, C-49, C-54
- **Method**: test
- **Test ref**: tests/test_specs_governance.py::test_governance_rejects_stray_file_under_evidence, tests/test_specs_governance.py::test_validate_specs_directory_detects_duplicates_and_illegal_subdirs, tests/test_specs_governance.py::test_governance_rejects_evidence_path_not_directory; Hostile: stray-survival
### AC-6: schema-2 dossier pointer required, pinned, and resolvable
- **Verifies**: C-23, C-24, C-25, C-26, C-27, C-28, C-48
- **Method**: test
- **Test ref**: tests/test_specs_governance.py::test_governance_requires_active_schema2_dossier_file, tests/test_specs_governance.py::test_governance_rejects_missing_dossier_field, tests/test_specs_governance.py::test_governance_rejects_wrong_active_dossier_path, tests/test_specs_governance.py::test_governance_rejects_wrong_archived_dossier_path, tests/test_specs_governance.py::test_governance_rejects_missing_archived_dossier_file; Hostile: dangling-pointer
### AC-7: new dossier negatives exist and legacy assertions hold
- **Verifies**: C-29, C-30, C-31, C-32, C-33, C-34, C-35, C-36, C-56, C-57
- **Method**: test
- **Test ref**: tests/test_specs_governance.py::test_governance_rejects_missing_dossier_field, tests/test_specs_governance.py::test_governance_rejects_wrong_active_dossier_path, tests/test_specs_governance.py::test_governance_rejects_wrong_archived_dossier_path, tests/test_specs_governance.py::test_validate_spec_file_accepts_valid_active_and_implemented_specs, tests/test_specs_governance.py::test_validate_spec_file_catches_negative_cases, tests/test_specs_governance.py::test_governance_allows_evidence_dir_for_active_schema2_spec, tests/test_specs_governance.py::test_governance_rejects_orphan_evidence_dir, tests/test_specs_governance.py::test_governance_rejects_stray_file_under_evidence, tests/test_specs_governance.py::test_governance_requires_active_schema2_dossier_file, tests/test_specs_governance.py::test_governance_docstrings_name_amended_contract, tests/test_specs_governance.py::test_governance_top_level_rejection_message_names_permitted_set; Hostile: legacy-weakening
### AC-8: governing references and rejection message name the successor contract
- **Verifies**: C-37, C-38, C-39, C-55
- **Method**: test
- **Test ref**: tests/test_specs_governance.py::test_governance_docstrings_name_amended_contract, tests/test_specs_governance.py::test_governance_top_level_rejection_message_names_permitted_set; grep -n 'ADR-026' .brain-79/decisions/adr-019-external-specs-and-requirements-standard.md; grep -n '### Superseded clauses' .brain-79/decisions/adr-026-spec79-schema-2-contract.md; Hostile: stale-reference
### AC-9: frozen and legacy specification surfaces stay byte-identical
- **Verifies**: C-40
- **Method**: inspection
- **Test ref**: inspection; Hostile: silent-edit
### AC-10: version surfaces, version manual, and the confined umbrella bullet stay untouched
- **Verifies**: C-41, C-42
- **Method**: inspection
- **Test ref**: inspection; Hostile: umbrella-scope-creep
### AC-11: wiki changes arrive only through the transactional write path
- **Verifies**: C-43, C-52
- **Method**: inspection
- **Test ref**: inspection; Hostile: direct-write
### AC-12: reconciled tree passes the frozen battery with pinned totals
- **Verifies**: C-44, C-45, C-46, C-47, C-53, C-58
- **Method**: ci
- **Test ref**: uv run brain79 lint --strict; uv run brain79 ci-check --enforcement strict; uv run pytest -q tests/test_specs_governance.py; uv run pytest -q tests/test_transitive_drift_and_ripple.py::test_golden_wiki_blueprint_verification; uv run pytest -q; bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-spec-contract-reconciliation.md --specs-root specs; bash scripts/check_test_totals.sh; ! bash scripts/check_test_totals.sh tests/fixtures/failing_capture.log > /tmp/t.out && test "$(cat /tmp/t.out)" = 'total=1048 passed=1027 failed=0 skipped=20 xfailed=1 xpassed=0 errors=0'; ! bash scripts/check_test_totals.sh /dev/null > /tmp/e.out && test ! -s /tmp/e.out; bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-phase-20-pypi-distribution.md --specs-root specs; Hostile: residual-red
