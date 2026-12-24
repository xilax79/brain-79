# Adversarial review: SPEC-202612-bounded-retrieval Amendment 2 round 2 (scoped pass 1)

Scope: diff `a31c7a60dfd09a156939ab4155091c700aca52d7..HEAD` for the Amendment 2 v2 changes (C-35 rewrite, `verification_commands` `bash smoke.sh` entry, AC-8 Test ref) and whether the three named `smoke.sh` checks can pass at HEAD and at REF (`f676b18` plus candidate `smoke.sh`) under C-35 without weakening protected surfaces.

Checks run:

- C-35 v2 protected-diff union (C-30 surfaces plus `AGENTS.md`, `CLAUDE.md`, `.brain-79/SCHEMA.md`, `src/brain79/templates/SCHEMA_GENERAL.md`, `specs/2026-12-phase-20-pypi-distribution.md`, with exclusions only for this spec and its evidence) yields an empty diff both at HEAD (E4 diff from `f676b18`) and at REF (`f676b18` plus candidate `smoke.sh`; only `smoke.sh` is modified and it is not protected).
- AC-10 (`NEW S1@e1-spec-contract AC-10`) and AC-10 (`NEW S3@e2--scars--roadmap AC-10`) pass at HEAD and at REF under that union; the scar-eradication spec exists at `f676b18`, and none of the protected paths changed in either tree.
- AC-11 (`NEW S3@e2--scars--roadmap AC-11`) allowlist extended by exactly the C-29 E4 paths not already allowed yields no disallowed paths at HEAD or at REF (`smoke.sh` alone at REF); the separate grep of `src/brain79/core/lint_organizational.py` in `git diff --name-only 8c700af` matches at HEAD and at REF because `f676b18` already contains the E3 change; the include-file check no longer has the vs-`f676b18` `context.py` clause that failed REF.
- The protected union strictly supersets the pre-amendment check-specific lists (adds E1/E2/E3 `specs/` protection, unlisted `src/brain79/` module protection, and retains all prior extras); the earlier weakening and REF-failure findings are closed.
- `validate_spec.sh specs/2026-12-bounded-retrieval.md --specs-root specs` exits 0 (draft advisories only).

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| - | - | - | - | No findings within the scoped Amendment 2 v2 changes. | - |

PASS
