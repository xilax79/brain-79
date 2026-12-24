---
type: decision
summary: adopt spec79 schema 2 as the default contract for new specifications and supersede the mapped ADR-019 clauses
status: accepted
date: 2026-12-21
deciders:
  - xilax79
related:
  - decisions/adr-019-external-specs-and-requirements-standard.md
last_updated: 2026-12-21
---

# ADR-026 — spec79 schema 2 contract

## Status

Accepted (2026-12-21). This ADR supersedes only the ADR-019 clauses mapped in the supersession table below, and every other ADR-019 clause stands.

## Context

ADR-019 defines the external specification standard for this repository: specifications live under `specs/` outside `.brain-79/`, are authored from `specs/TEMPLATE.md`, and are enforced by `tests/test_specs_governance.py`. Newer specifications are now authored under the spec79 schema 2 contract, which differs from ADR-019 in its frontmatter, section set, contract-item numbering, dossier layout, review, freezing, lifecycle, and verification surfaces. Without a governing decision, those differences would read as either a blanket replacement of ADR-019 or as unauthorized deviations from it. This ADR adopts schema 2 scopedly: only the enumerated ADR-019 clauses are superseded, only to the extent mapped below, and specifications already frozen under schema 1 are untouched.

## Decision

- **Default contract**: schema 2 is the default contract for every new specification.
- **Frozen specifications stay frozen**: a specification frozen under schema 1 stays schema 1 and is never migrated.
- **Legacy template retained during the transition**: `specs/TEMPLATE.md` remains the schema-1 template until a later stage regenerates it, and new schema-1 specifications may still be authored from it during the transition.
- **Authoring surface for schema 2**: the spec79 schema-2 template is the authoring surface for new schema-2 specifications.

### Adopted schema-2 elements

The adopted schema-2 elements are the following closed list:

1. The `spec_schema: 2` frontmatter marker.
2. Exactly the four schema-2 H2 sections (`Invariants and non-goals`, `Behavioral contract`, `Execution slices`, `Acceptance criteria (Given / When / Then)`) with contiguous `C-<n>` contract items.
3. `AC-<n>` entries verifying `C-<n>` ids.
4. An unfrozen dossier at `specs/evidence/<spec-stem>/dossier.md` for active specifications and at `specs/archive/<spec-stem>/evidence/dossier.md` after closure, where `<spec-stem>` is the specification filename without the `.md` suffix.
5. A priced two-pass adversarial review.
6. `frozen_sha256` over the canonical contract hash.
7. Lifecycle transitions only through `close_spec.sh`.
8. Frozen `verification_commands`.

### Superseded clauses

| ADR-019 locator | Superseded fragment | Replacement and scope |
| --- | --- | --- |
| Line 61, allowed subdirectories | "Allowed subdirectories under `specs/`: `specs/archive/` (closed ADR-019 specs) and `specs/archive/legacy/` (pre-ADR-019 historical design docs). Unrecognized subdirectories under `specs/` are rejected by CI." | For specifications of both schemas: `specs/evidence/` is also a permitted subdirectory; `specs/archive/` and `specs/archive/legacy/` remain permitted, and unrecognized subdirectories are still rejected. |
| Line 68, template sentence | "Every new specification is authored from `specs/TEMPLATE.md` and includes:" | For schema-2 specifications only: new schema-2 specifications are authored from the spec79 schema-2 template. Schema-1 specifications continue to be authored from `specs/TEMPLATE.md`. |
| Line 69, frontmatter list | "Frontmatter: `spec_id`, `title`, `target_version` (informational), `status`, `owner`, `last_updated`, `related_wiki` (existing `.brain-79/` context articles), and `target_wiki` (`.brain-79/` living manuals to create or update by closure)." | For schema-2 specifications only: the schema-2 frontmatter, headed by the `spec_schema: 2` marker and carrying the `dossier` pointer, `frozen_sha256`, and frozen `verification_commands` from the closed list above. |
| Line 70, sections list | "Sections: `Problem statement and goal`, `Non-goals (out of scope)`, `Dependencies`, `Constraints and invariants` (linking canonical ADRs rather than duplicating prose), `Open questions`, `Requirements (EARS)`, `Interface and error contract` (aligned with `architecture/dispatcher.md` exit codes), `Migration and rollout`, `Acceptance criteria (Given / When / Then)` with `Verifies: R-X.Y`, `Method: test \| inspection \| demo \| ci`, and `Test ref`, `Wiki impact map`, `Verification gate`, `Amendments`, and `Wiki distillation checklist`." | For schema-2 specifications only: exactly the four schema-2 H2 sections with contiguous `C-<n>` contract items, and `AC-<n>` entries verifying `C-<n>` ids. |
| Lines 71-72, approval gate | "**Approval gate**: only the `owner` may transition a spec from `draft` to `approved`, and only after every item in `## Open questions` is resolved (`[x]`). Agents MUST NOT implement a `draft` specification." Enforcement note: "*Enforcement scope note*: while `brain-79` remains a single-maintainer repository, `owner`-only approval is enforced via PR review rather than GitHub `CODEOWNERS`; …" | For schema-2 specifications only: owner approval is retained, the prohibition on implementing a `draft` specification is retained, and the line-72 enforcement note is retained; the approval mechanism is replaced by `close_spec.sh` after a pass-2 PASS verdict, and the open-questions precondition is replaced by the spec79 validator gate for approved status. |
| Line 73, mid-flight changes | "**Mid-flight changes**: contract adjustments during `in_progress` MUST be appended to `## Amendments` and reflected in affected `R-X.Y` / `AC-*` entries." | For schema-2 specifications only: contract adjustments are expressed in the contiguous `C-<n>` items and the `AC-<n>` entries verifying them, under `frozen_sha256` over the canonical contract hash, rather than as appended `R-X.Y` amendments. |
| Line 83, allowed subdirectories | "Rejects unrecognized subdirectories under `specs/` (only `specs/archive/` and `specs/archive/legacy/` are permitted)." | For specifications of both schemas: `specs/evidence/` is also permitted; only `specs/archive/`, `specs/archive/legacy/`, and `specs/evidence/` are permitted subdirectories. |
| Line 84, validation sentence | "Validates `specs/TEMPLATE.md` sections, filename ↔ `spec_id` correspondence, global `spec_id` uniqueness, active-vs-archive status hygiene, zero open questions on `approved`/`in_progress`/`implemented`, existing `related_wiki` targets, valid `Method:` values, and complete `R-X.Y` ↔ `AC-*` bidirectional traceability." | For schema-2 specifications only: the template-sections check, filename correspondence, global uniqueness, status hygiene, and `Method:` values in {test, inspection, demo, ci} are retained; the complete traceability check, the existing-`related_wiki` check, and the zero-open-questions check are superseded. |
| Line 85, closure gate | "**Closure and distillation gate (`status: implemented`)**: requires at least one `target_wiki` entry, zero `TBD` in `Test ref`, verifies that every `Method: test` node ID points to an existing test file, requires every item in `## Wiki distillation checklist` to be checked (`[x]`), and verifies that every `target_wiki` and `## Wiki impact map` article exists under `.brain-79/`." | For schema-2 specifications only: closure is a lifecycle transition only through `close_spec.sh`, after which the dossier lives at `specs/archive/<spec-stem>/evidence/dossier.md`; the frozen `verification_commands` gate the transition. |

The locators in this table refer to ADR-019 as of stage base `26798d2`, before the related-entry edit that shifted later lines by one.

### Clauses that stand unchanged

The ADR-019 clauses that stand unchanged are:

- Section 1 scope.
- Section 2 threshold.
- Section 3 naming and lifecycle states and single archive rule.
- Section 5 one-way boundary.
- Section 6 one-way boundary.
- Section 6 spec-like-file blocks.
- Section 6 filename correspondence.
- Section 6 global uniqueness.
- Section 6 status hygiene.
- Section 6 `Method:` values in {test, inspection, demo, ci}.
- Section 6 template-sections checks.

### Transitional exception

The `AGENTS.md` and `CLAUDE.md` Project-notes authoring pointers and the roadmap authoring sentence remain legacy pointers until the later regeneration stage. From the adoption of this ADR, ADR-026 governs authoring.

## Consequences

- **Positive**: new specifications have one default contract, frozen schema-1 specifications are never migrated, and the supersession is scoped row by row instead of replacing ADR-019 wholesale.
- **Negative**: the schema-1 and schema-2 templates coexist during the transition, and the `AGENTS.md`, `CLAUDE.md`, and roadmap authoring pointers stay legacy until the regeneration stage.
- **Enforcement note**: mechanical governance must be aligned to this contract for the evidence and dossier rules to be checked automatically; until then, this ADR governs authoring by inspection.
- **Rollback**: a plain revert of this adoption before first publication removes ADR-026 and restores ADR-019 unamended.

---

[← Back to Index](../INDEX.md)
