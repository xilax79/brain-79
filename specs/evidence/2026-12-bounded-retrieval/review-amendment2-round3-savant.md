# Amendment 2 v3 scoped review (savant, pass 1)

Scope: only the C-35 src-exclusions patch in `specs/2026-12-bounded-retrieval.md`, diffed against `62cb88c`, plus whether the three named `smoke.sh` checks pass at HEAD and at REF (`f676b18` plus candidate `smoke.sh`) under the patched C-35 without weakening protected surfaces. The `adversarial.rounds` bump and the dossier ledger rows in the same commit are records, not contract changes. No spec or product code was edited.

## Verification

- C-35 now reads: protected diffs are the union of the C-30 surfaces and the check-specific paths, with exclusions only for this spec/evidence and the four C-29 src paths (`core/context.py`, `core/orient.py`, `cli/dispatch.py`, `server.py`). The four exclusions are exactly the `src/` paths C-29 lists, so they encode C-30's "unlisted `src/brain79/` modules" rather than weakening it.
- HEAD (`5657d17`): `NEW S1@e1-spec-contract AC-10` PASS (protected diff empty, including `src/brain79` minus the four), `NEW S3@e2--scars--roadmap AC-10` PASS, `NEW S3@e2--scars--roadmap AC-11` PASS (changed non-empty, disallowed empty after the C-29 E4 allowlist additions, vs-`8c700af` lint clause present).
- REF (`f676b18` plus candidate `smoke.sh`): all three PASS (only `smoke.sh` differs from the base, so every protected diff is empty and the historical lint clause is present).
- Protected surfaces are a superset of the original checks: `AGENTS.md`, `CLAUDE.md`, `.brain-79/SCHEMA.md`, `src/brain79/templates/SCHEMA_GENERAL.md`, `specs/2026-12-phase-20-pypi-distribution.md`, all C-30 surfaces, and E2/E3 spec and evidence remain protected. Full `bash smoke.sh` was not executed; only the three named checks were evaluated.

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| - | - | - | - | No findings in scope: the four C-29 src exclusions make the protected diff empty at HEAD and REF while the union retains the C-30 surfaces and the check-specific paths. | - |

Credits: 0 of 10.

PASS
