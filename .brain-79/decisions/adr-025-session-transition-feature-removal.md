---
type: decision
summary: "remove the session-transition feature before first publication and supersede the scoped clauses of ADR-002, ADR-016, and ADR-024"
status: accepted
deciders:
  - xilax79
related:
  - decisions/adr-002-immutable-handoffs.md
  - decisions/adr-016-handoff-freshness-and-authority-decay.md
  - decisions/adr-024-on-disk-format-stability-and-hierarchical-index.md
date: 2026-12-18
last_updated: 2026-12-18
---

# ADR-025 — Removal of the session-transition feature before first publication

## Status

Accepted (2026-12-18). Supersedes ADR-002 and ADR-016 entirely, and the scoped session-transition clauses of ADR-024.

## Context

The session-transition feature (immutable timestamped transition files under a dedicated wiki directory, with freshness evaluation, authority decay, and an operational purge) predates first publication. It adds a second, perishable source of session state next to the governed wiki, while harness-native compaction already covers raw session continuity. Before the first PyPI release, the project can still subtract the feature cleanly: no published format promise exists yet, and the two-call protocol (`brain79_orient` at session start, `brain79_session_commit` at session end) survives unchanged without it.

## Decision

1. **Remove the feature entirely**: `brain79_orient` never surfaces transition state, `brain79_session_commit` rejects the retired top-level key before writing any file, the three legacy CLI subcommands (`handoff-write`, `handoff-read`, `handoff-purge`) are unknown commands, and the `handoff.py` / `handoff_freshness.py` modules are deleted with zero remaining references in `src/brain79/`.
2. **Supersedes ADR-002** (immutable transition records): timestamped transition files, overwrite prohibition, and purge semantics are retired with the feature. No replacement artifact is introduced.
3. **Supersedes ADR-016** (freshness and authority decay): provenance capture, deterministic freshness evaluation, and decay states are retired. Authority order remains `code and git > wiki`; drift detection over governed articles replaces transition-state diagnostics.
4. **Supersedes the scoped clauses of ADR-024 only**: the `handoff_layout` SCHEMA key, the scoped transition directory layout and discovery rules, and the `handoffs/** !merge` gitattributes entry are removed. Every other ADR-024 clause stands unchanged: hierarchical bounded indexes and sharding, `x_*` extension keys, the single-file `drift.lock` v2.0, and the forward-compatibility policy.
5. **Schema v4 by subtraction**: `CURRENT_SCHEMA_VERSION` becomes 4 and every other on-disk difference is a removal. Fresh wikis are born at version 4 with no transition directory.
6. **Migration preserves legacy bytes**: `brain79 migrate --apply` on a v3 wiki rewrites `SCHEMA.md` to version 4 and copies each legacy transition file verbatim to `_raw/sessions/<source basename>` with deterministic collision naming, removing the legacy tree only after every copy succeeds; a second apply is a byte-identical no-op. `brain79 doctor` warns once on legacy wikis and `doctor --fix` applies the migration.
7. **Summary-only commits keep pre-removal behavior**: a commit carrying only a `session_summary` succeeds on a clean tree (raw session log only) and keeps the existing ripple rejection on a dirty tree. The former knowledge-session rejection and the transition-keyed ripple exemption are retired and not re-implemented.

## Consequences

- **Positive**: one fewer perishable state surface to govern; orient output, commit validation, and lifecycle hooks lose a whole failure class; the committed wiki format shrinks by subtraction only.
- **Negative**: sessions lose the structured transition artifact (completed work, pending work, boot instruction). Durable findings must be persisted as wiki articles or raw session logs through the normal commit paths.
- **Rollback**: available only before first PyPI publication, as a plain `git revert`. After publication there is no rollback promise; forward-fix only.

---

[← Back to Index](../INDEX.md)
