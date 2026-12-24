---
spec_schema: 2
spec_id: SPEC-202612-spec-contract-reconciliation
title: Reconcile the external spec contract with spec79 schema 2
kind: refactor
status: draft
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
  - .brain-79/decisions/adr-025-session-transition-feature-removal.md
  - tests/test_specs_governance.py
verification_commands:
  - uv run pytest -q tests/test_specs_governance.py
  - uv run pytest -q tests/test_transitive_drift_and_ripple.py::test_golden_wiki_blueprint_verification
  - uv run pytest -q tests/test_phase11_release_docs.py tests/test_public_readiness.py
  - uv run pytest -q
  - uv run brain79 lint --strict
  - uv run brain79 ci-check --enforcement strict
adversarial:
  status: pending
  reviewer: pending
  rounds: 0
frozen_sha256: PENDING
---

# Reconcile the external spec contract with spec79 schema 2

## Invariants and non-goals

- Scar purging, roadmap compaction, and every product mechanism from the audit stay out of scope; later stages own them.
- No change to `src/brain79/` runtime code, the wiki on-disk format, or any spec file that already exists at the stage base.
- `specs/TEMPLATE.md`, managed `AGENTS.md` and `CLAUDE.md` blocks, and harness protocol templates stay byte-identical; a later stage owns their regeneration.
- No version bump: `src/brain79/__init__.py`, `pyproject.toml`, and release notes stay unchanged.
- Frozen schema-1 specs stay frozen schema-1 specs; this spec migrates no existing spec to schema 2.
- `main` stays untouched and nothing is pushed; rollback is a plain revert of the stage merge before first publication.

## Behavioral contract

- **C-1**: THE repository SHALL contain `.brain-79/decisions/adr-026-spec79-schema-2-contract.md` with frontmatter `type: decision`, `status: accepted`, `date: 2026-12-21`, `last_updated: 2026-12-21`, `deciders: [xilax79]`, a one-line `summary`, `related` containing `decisions/adr-019-external-specs-and-requirements-standard.md`, a closing backlink, and a `## Status` section recording acceptance on that date.
- **C-2**: ADR-026 SHALL state that schema 2 is the default contract for every new specification and that schema 1 remains the governed legacy format for specifications already frozen under it, with no migration of a frozen schema-1 specification.
- **C-3**: ADR-026 SHALL enumerate the adopted schema-2 elements as a closed list: the `spec_schema: 2` frontmatter marker; a behavioral contract of contiguous `C-<n>` items under exactly four H2 sections; `AC-<n>` entries verifying `C-<n>` ids; an unfrozen dossier at `specs/evidence/<spec-stem>/dossier.md`; a priced two-pass adversarial review; `frozen_sha256` over the canonical contract hash; lifecycle transitions only through `close_spec.sh`; and frozen `verification_commands`.
- **C-4**: ADR-026 SHALL contain a supersession table with one row per superseded ADR-019 sentence locator, covering section 3 allowed subdirectories, section 4 template sentence, section 4 frontmatter list, section 4 sections and requirements list, section 4 approval gate, section 4 mid-flight changes, section 6 allowed subdirectories, and section 6 traceability and closure sentences, each row scoped to schema-2 specifications where the locator also governs schema 1.
- **C-5**: ADR-019 SHALL keep `status: accepted` and SHALL gain, inside its existing `## Status` section, a statement that the clauses enumerated in ADR-026 are superseded for schema-2 specifications and every other clause stands; its `related` SHALL gain the ADR-026 path and its `last_updated` SHALL equal the C-1 date, and no other line of ADR-019 SHALL change.
- **C-6**: WHEN `validate_specs_directory` runs, THE validator SHALL accept `specs/evidence/` as a permitted top-level subdirectory, SHALL report an error naming each child directory whose name matches no active spec file directly under `specs/`, SHALL report an error naming each regular file directly under `specs/evidence/`, and SHALL keep reporting every other top-level subdirectory besides `archive/` and `evidence/`.
- **C-7**: WHEN a schema-2 specification is validated, THE validator SHALL require a `dossier` frontmatter field; for an active specification the value SHALL equal `specs/evidence/<spec-stem>/dossier.md` and SHALL resolve to an existing file, and for an archived specification the value SHALL resolve to an existing file, with every violation naming the specification file.
- **C-8**: THE governance test file SHALL contain `test_governance_allows_evidence_dir_for_active_schema2_spec`, `test_governance_rejects_orphan_evidence_dir`, `test_governance_rejects_stray_file_under_evidence`, and `test_governance_requires_active_schema2_dossier_file`, and the existing schema-1 positive and negative tests SHALL pass with unchanged assertions about schema-1 behavior.
- **C-9**: THE governance test file SHALL name ADR-026 as co-governing contract in its module docstring and in the `validate_spec_file` docstring, and its subdirectory rejection message SHALL name the permitted set `archive/`, `evidence/`, and `archive/legacy/`.
- **C-10**: THE candidate diff against the stage base SHALL NOT modify `specs/TEMPLATE.md`, any specification file under `specs/archive/`, or the active schema-1 specification present at the stage base.
- **C-11**: `.brain-79/features/version-governance.md` SHALL be byte-identical at the candidate commit and at the stage base commit.
- **C-12**: WHEN the implementation commits any `.brain-79/` change, THE change SHALL be written only through `brain79_session_commit`, integrated inside the owning `##` section of the target article, with `last_updated` refreshed in the same commit as the body change.
- **C-13**: WHEN the frozen verification battery runs at the candidate commit, THE run SHALL exit 0 for `brain79 lint --strict` with 0 errors and 0 warnings, for `brain79 ci-check --enforcement strict`, for the specifications governance tests, for the golden blueprint test, for the release-docs tests, and for the public-readiness tests, and the full-suite totals SHALL satisfy total >= stage-base total and skipped delta <= 0 measured in the same environment.

## Execution slices

| Stage | Scope | AC coverage | Depends on |
|---|---|---|---|
| S1 | ADR-026 adoption and ADR-019 evolution note through the wiki write path | AC-1, AC-2, AC-3, AC-4, AC-5, AC-11, AC-12 | - |
| S2 | Governance alignment in `tests/test_specs_governance.py` | AC-6, AC-7, AC-8, AC-9, AC-10 | S1 |
| S3 | Frozen battery on the reconciled tree | AC-13 | S2 |

## Acceptance criteria (Given / When / Then)

### AC-1: adoption decision record exists with the pinned frontmatter
- **Verifies**: C-1
- **Method**: inspection
- **Test ref**: inspection; Hostile: missing-field

### AC-2: schema 2 is the default and frozen schema 1 stays put
- **Verifies**: C-2
- **Method**: inspection
- **Test ref**: inspection; Hostile: format-drift

### AC-3: adopted elements are enumerated as a closed list
- **Verifies**: C-3
- **Method**: inspection
- **Test ref**: inspection; Hostile: silent-omission

### AC-4: superseded clauses are enumerated per locator
- **Verifies**: C-4
- **Method**: inspection
- **Test ref**: inspection; Hostile: blanket-supersession

### AC-5: predecessor decision carries the scoped evolution note only
- **Verifies**: C-5
- **Method**: inspection
- **Test ref**: inspection; Hostile: wholesale-rewrite

### AC-6: evidence directory rule accepts matched dossiers and rejects orphans and stray files
- **Verifies**: C-6
- **Method**: test
- **Test ref**: tests/test_specs_governance.py::test_governance_allows_evidence_dir_for_active_schema2_spec, tests/test_specs_governance.py::test_governance_rejects_orphan_evidence_dir, tests/test_specs_governance.py::test_governance_rejects_stray_file_under_evidence; Hostile: orphan-survival

### AC-7: schema-2 dossier pointer must resolve
- **Verifies**: C-7
- **Method**: test
- **Test ref**: tests/test_specs_governance.py::test_governance_requires_active_schema2_dossier_file; Hostile: dangling-pointer

### AC-8: pinned governance tests exist and legacy assertions hold
- **Verifies**: C-8
- **Method**: test
- **Test ref**: tests/test_specs_governance.py::test_repository_specs_comply_with_adr_019; Hostile: legacy-weakening

### AC-9: governing contract references name the successor decision
- **Verifies**: C-9
- **Method**: inspection
- **Test ref**: inspection; Hostile: stale-reference

### AC-10: frozen and legacy specification surfaces stay byte-identical
- **Verifies**: C-10
- **Method**: inspection
- **Test ref**: inspection; Hostile: silent-edit

### AC-11: version governance manual stays untouched
- **Verifies**: C-11
- **Method**: inspection
- **Test ref**: inspection; Hostile: scope-creep

### AC-12: wiki changes arrive only through the transactional write path
- **Verifies**: C-12
- **Method**: inspection
- **Test ref**: inspection; Hostile: direct-write

### AC-13: reconciled tree passes the frozen battery with non-decreasing totals
- **Verifies**: C-13
- **Method**: ci
- **Test ref**: uv run brain79 lint --strict; Hostile: residual-red
