# Adversarial review: SPEC-202612-bounded-retrieval Amendment 2 round 3 (scoped pass 1)

Scope: diff `62cb88c..HEAD` for the C-35 src-exclusions patch and whether the three named `smoke.sh` checks can pass at HEAD and at REF (`f676b18` plus candidate `smoke.sh`) under the patched C-35 without weakening protected surfaces.

Checks run:

- Patched C-35 protected-diff union (C-30 surfaces plus `AGENTS.md`, `CLAUDE.md`, `.brain-79/SCHEMA.md`, `src/brain79/templates/SCHEMA_GENERAL.md`, `specs/2026-12-phase-20-pypi-distribution.md`, excluding only this spec/evidence and the four C-29 src paths `src/brain79/core/context.py`, `src/brain79/core/orient.py`, `src/brain79/cli/dispatch.py`, `src/brain79/server.py`) is empty at HEAD against `f676b18`; unlisted `src/brain79/` modules remain protected.
- Same protected diff at REF (`f676b18` plus candidate `smoke.sh`) is empty (`git diff --name-only f676b18` shows only `smoke.sh`, which is not protected).
- The separate `git diff --name-only 8c700af` grep for `src/brain79/core/lint_organizational.py` matches at HEAD and at REF; the AC-11 allowlist extension and protected conditions leave `disallowed` empty and `changed` non-empty at both trees, so all three checks (`NEW S1@e1-spec-contract AC-10`, `NEW S3@e2--scars--roadmap AC-10`, `NEW S3@e2--scars--roadmap AC-11`) pass at HEAD and at REF.
- The exclusion of the four C-29 src paths is confined to paths C-29 already admits and does not weaken the C-30 protected surfaces or any retained check-specific path.
- `validate_spec.sh specs/2026-12-bounded-retrieval.md --specs-root specs` exits 0 (draft advisories only).

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| - | - | - | - | No findings within the scoped C-35 src-exclusions patch. | - |

PASS
