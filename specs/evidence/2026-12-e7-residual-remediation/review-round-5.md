# Adversarial review round 5 (Amendment 1) — SPEC-202612-e7-residual-remediation

Amendment review under priced budget 6 (blocker 4, major 2, minor 0). Reviewer: `pi` + `opencode-go/subq-savant-1.4-free` at effort `high` (fresh session). Scope restricted to the Amendment 1 lines: the `context_refs` removal, the two `verification_commands` path changes, and the evidence-file path redactions.

## Verified facts

- Delta against the frozen round-4 contract (`git diff HEAD -- specs/2026-12-e7-residual-remediation.md` in the reviewed tree): exactly one removed `context_refs` entry and the two `verification_commands` lines changed from an owner-absolute validator path to `"$HOME/..."`. No C item, Execution slice, or Acceptance criterion line appears in the delta, so the contract, slices, and ACs are byte-identical.
- `bash "$HOME/.agents/skills/spec79/scripts/validate_spec.sh" specs/2026-12-e7-residual-remediation.md --specs-root specs --print-hash` exits 0 and prints `9c0f25dd69a545b91e309f0aaca94b7754e8f128299433550816cb93464b37bb`. The frontmatter `frozen_sha256` is still `00164669...`, the pre-amendment hash; the task states it is refreshed after this verdict, so the mismatch is expected and not a finding.
- The sibling command on `specs/2026-12-generator-process-rules.md` also exits 0.
- `$HOME` is expanded inside the double-quoted word (parameter expansion applies inside double quotes); all seven `verification_commands` parse under `bash -n`.
- The removed `context_refs` entry is not referenced anywhere in the spec body, so removal leaves no dangling citation; the validator resolves every remaining `context_refs` path (exit 0).
- Public-readiness: no tracked file in the reviewed tree contains the owner-absolute home prefix (`git ls-files -z | xargs -0 grep -l` returns zero), and `tests/test_public_readiness.py::test_no_owner_absolute_paths_in_tree` passes. The evidence redactions cover every previously offending evidence file.

## Non-credit observation

- The redacted evidence records (dossier preflight lines and the contract snapshots) render the validator command as `bash "~/.agents/..."`. A quoted tilde does not expand, so that recorded command would exit 127 if pasted. It is evidence prose only, not a contract verification command (the spec itself uses `$HOME`), so it does not affect a C item or AC; suggest `$HOME` uniformly in a later cleanup.

## Findings

| ID | Severity | Provenance | Location | Evidence | Required change |
|---|---|---|---|---|---|
| — | none | — | — | No blocker or major within the Amendment 1 scope. | — |

PASS
